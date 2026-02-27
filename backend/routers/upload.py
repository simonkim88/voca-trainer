import logging
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

try:
    from ..dependencies import gemini_service, get_db, pdf_parser, upload_service, word_extractor
    from ..models import Document, Word
    from ..schemas import ConfirmDocumentUploadRequest, ConfirmUploadRequest
    from ..tasks import analyze_document_words
except ImportError:
    from dependencies import gemini_service, get_db, pdf_parser, upload_service, word_extractor
    from models import Document, Word
    from schemas import ConfirmDocumentUploadRequest, ConfirmUploadRequest
    from tasks import analyze_document_words

logger = logging.getLogger(__name__)
router = APIRouter(tags=["upload"])


@router.post("/api/upload")
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    min_level: str = Form("C2", description="Minimum CEFR level"),
    max_words: int = Form(50, description="Maximum words to extract"),
    language: str = Query("auto", description="Target language: auto, en, ja, zh"),
    preview: bool = Query(False, description="Preview mode: extract only, do not save"),
    db: Session = Depends(get_db),
):
    """Upload a document and extract vocabulary."""
    logger.info(
        "[UPLOAD] Starting upload for %s min_level=%s max_words=%s language=%s preview=%s",
        file.filename,
        min_level,
        max_words,
        language,
        preview,
    )

    try:
        content = await file.read()
        logger.info("[UPLOAD] File size: %d bytes", len(content))

        if not content:
            raise HTTPException(status_code=400, detail="File is empty")

        try:
            parsed = pdf_parser.extract_text_from_bytes(content, file.filename)
            logger.info("[UPLOAD] Successfully parsed document")
            logger.info("[UPLOAD] Extracted text length: %d characters", len(parsed["text"]))
            logger.info("[UPLOAD] Extracted sentences: %d", len(parsed["sentences"]))

            if len(parsed["sentences"]) > 0:
                logger.info("[UPLOAD] First sentence sample: %s", parsed["sentences"][0][:100])
        except ValueError as e:
            logger.error("[UPLOAD ERROR] Parsing failed: %s", str(e))
            raise HTTPException(status_code=400, detail=f"Failed to parse document: {str(e)}")
        except Exception as e:
            logger.error("[UPLOAD ERROR] Unexpected parsing error: %s", str(e))
            logger.exception("Unexpected error while parsing")
            raise HTTPException(status_code=500, detail=f"Unexpected error while parsing: {str(e)}")

        try:
            extracted_words = word_extractor.extract_with_sentences(
                parsed["sentences"],
                min_level=min_level,
                max_words=max_words * 2 if (language == "ja" and min_level == "N1") else max_words,
                lang_hint=language,
            )
            logger.info("[UPLOAD] Successfully extracted %d words", len(extracted_words))
        except Exception as e:
            logger.error("[UPLOAD ERROR] Word extraction failed: %s", str(e))
            logger.exception("Word extraction failed")
            raise HTTPException(status_code=500, detail=f"Failed to extract words: {str(e)}")

        if language == "ja" and min_level == "N1":
            logger.debug("Applying AI filtering for JLPT N1")
            words_to_check = list(set([w["word"] for w in extracted_words]))
            n1_words = await gemini_service.filter_jlpt_n1_words(words_to_check)
            logger.debug("AI identified %d N1 words out of %d", len(n1_words), len(words_to_check))
            n1_set = set(n1_words)
            extracted_words = [w for w in extracted_words if w["word"] in n1_set]
            extracted_words.sort(key=lambda x: -x["frequency"])
            extracted_words = extracted_words[:max_words]

        if preview:
            return {
                "message": "Preview generated",
                "preview": True,
                "filename": file.filename,
                "file_type": parsed["metadata"].get("file_type", "unknown"),
                "author": parsed["metadata"].get("author", ""),
                "total_extracted": len(extracted_words),
                "words": extracted_words,
            }

        doc = Document(
            filename=file.filename,
            file_type=parsed["metadata"].get("file_type", "unknown"),
            author=parsed["metadata"].get("author", ""),
            total_words_extracted=len(extracted_words),
            processed=1,
        )
        db.add(doc)
        db.commit()

        saved_words = []
        for word_data in extracted_words:
            existing = db.query(Word).filter(Word.word == word_data["word"]).first()
            if existing:
                saved_words.append(existing)
                continue

            new_word = Word(
                word=word_data["word"],
                pos=word_extractor.get_pos_full_name(word_data.get("pos", "")),
                cefr_level=word_data.get("cefr_level", "C1"),
                source_document=file.filename,
                author=parsed["metadata"].get("author", ""),
                original_sentence=word_data.get("original_sentence", ""),
            )
            db.add(new_word)
            saved_words.append(new_word)

        db.commit()

        new_word_ids = [w.id for w in saved_words]
        if new_word_ids:
            background_tasks.add_task(analyze_document_words, new_word_ids)

        return {
            "message": "Document processed successfully. AI analysis started in background.",
            "document_id": doc.id,
            "words_extracted": len(extracted_words),
            "words_saved": len(saved_words),
            "words": [{"word": w.word, "level": w.cefr_level} for w in saved_words],
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error("[UPLOAD ERROR] Unexpected error in upload endpoint: %s", str(e))
        logger.exception("Unexpected upload endpoint error")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.post("/api/upload/confirm")
async def confirm_upload(
    request: ConfirmDocumentUploadRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """Confirm and save selected words from preview."""
    try:
        doc = Document(
            filename=request.filename,
            file_type=request.file_type,
            author=request.author,
            total_words_extracted=len(request.words),
            processed=1,
        )
        db.add(doc)
        db.commit()

        saved_words = []
        for word_data in request.words:
            existing = db.query(Word).filter(Word.word == word_data["word"]).first()
            if existing:
                pass
            else:
                new_word = Word(
                    word=word_data["word"],
                    pos=word_extractor.get_pos_full_name(word_data.get("pos", "")),
                    cefr_level=word_data.get("cefr_level", "C1"),
                    source_document=request.filename,
                    author=request.author,
                    original_sentence=word_data.get("original_sentence", ""),
                )
                db.add(new_word)
                saved_words.append(new_word)

        db.commit()

        new_word_ids = [w.id for w in saved_words]
        if new_word_ids:
            background_tasks.add_task(analyze_document_words, new_word_ids)

        return {
            "message": f"Successfully saved {len(saved_words)} words.",
            "document_id": doc.id,
            "words_saved": len(saved_words),
        }

    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/api/upload-wordlist/preview")
async def upload_word_list_preview(
    file: UploadFile = File(...),
    language: str = Query("en", description="Target language: en, ja, zh"),
):
    """Parse file and return list of words for user selection."""
    try:
        content = await file.read()
        words = upload_service.parse_word_list_file(content, file.filename)

        if not words:
            raise HTTPException(status_code=400, detail="No words found in file")

        logger.debug("Parsed %d words for preview", len(words))
        return {"words": words, "count": len(words), "filename": file.filename}

    except Exception as e:
        logger.error("Upload preview error: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/api/upload-wordlist/confirm")
async def upload_word_list_confirm(
    request: ConfirmUploadRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """Save selected words to database."""
    try:
        words = request.words
        language = request.language
        filename = request.filename

        if not words:
            raise HTTPException(status_code=400, detail="No words selected")

        logger.debug("Confirming upload for %d words", len(words))

        saved_words = []
        words_to_analyze_ids = []

        for word_str in words:
            existing = db.query(Word).filter(Word.word == word_str).first()
            if existing:
                saved_words.append(existing)
                if not existing.korean_meaning:
                    words_to_analyze_ids.append(existing.id)
                continue

            level = word_extractor._get_cefr_level(word_str, language)

            new_word = Word(
                word=word_str,
                pos="Unknown",
                cefr_level=level,
                source_document=filename,
                original_sentence="",
                review_count=0,
            )
            db.add(new_word)
            db.flush()
            saved_words.append(new_word)
            words_to_analyze_ids.append(new_word.id)

        db.commit()

        if words_to_analyze_ids:
            background_tasks.add_task(analyze_document_words, words_to_analyze_ids)

        return {
            "message": "Word list confirmed and processing started",
            "total_words": len(saved_words),
            "preview": [w.word for w in saved_words[:10]],
        }

    except Exception as e:
        db.rollback()
        logger.error("Upload confirm error: %s", e)
        raise HTTPException(status_code=500, detail=str(e))
