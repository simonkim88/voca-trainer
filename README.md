# Vocabulary Trainer

AI 기반 외국어 단어 학습 시스템. Google Gemini API를 활용한 단어 분석, 7종 퀴즈, 간격 반복(SRS) 알고리즘으로 효율적인 어휘 학습을 지원합니다.

## Features

### 단어 학습
- **문서 업로드** - PDF/EPUB/TXT에서 자동 단어 추출 및 난이도 분류
- **AI 단어 분석** - Google Gemini를 활용한 뜻, 어원, 유의어, 예문, 콜로케이션 분석
- **다국어 지원** - 영어 (CEFR A1~C2), 일본어 (JLPT N5~N1), 중국어

### 퀴즈 (7종)
| 유형 | 설명 |
|------|------|
| 종합 (Mixed) | 모든 유형 랜덤 출제 |
| 뜻 → 단어 | 한국어 뜻을 보고 단어 선택 |
| 단어 → 뜻 | 단어를 보고 뜻 선택 |
| 빈칸 채우기 | 문장의 빈칸에 들어갈 단어 선택 |
| 리스닝 | TTS 음성을 듣고 뜻 맞추기 |
| 스펠링 | 뜻을 보고 단어 직접 입력 |
| 딕테이션 | 음성을 듣고 단어 타이핑 |

### 간격 반복 (SRS)
- **SM-2 알고리즘** - SuperMemo 2 기반 복습 스케줄링
- **FSRS 알고리즘** - Free Spaced Repetition Scheduler 지원 (선택)
- **적응형 난이도** - 연속 정답/오답에 따라 난이도 자동 조절

### 게이미피케이션
- **XP & 레벨** - 학습 활동에 따른 경험치 획득 및 레벨업
- **배지 12종** - 첫 단어 학습, 연속 학습, 퀴즈 만점 등
- **스트릭** - 연속 학습일 추적

### 기타
- **TTS 음성 재생** - Edge-TTS 기반 원어민 발음 (영/일/중/한)
- **발음 비교** - Web Speech API로 내 발음 녹음 및 비교
- **AI 스토리 생성** - 학습 단어를 활용한 맞춤형 스토리
- **Obsidian / Anki 내보내기**
- **연관 단어 네트워크** - 유의어, 같은 레벨 단어 연결

## Tech Stack

- **Backend**: Python, FastAPI, SQLAlchemy, SQLite
- **Frontend**: Vanilla JavaScript, HTML, CSS
- **AI**: Google Gemini API
- **TTS**: Microsoft Edge-TTS
- **SRS**: SM-2 / FSRS

## Setup

### 요구 사항
- Python 3.9+
- Google Gemini API Key ([발급](https://aistudio.google.com/apikey))

### 설치 및 실행

```bash
# 1. 클론
git clone https://github.com/simonkim88/voca-trainer.git
cd voca-trainer

# 2. 환경변수 설정
cp .env.example .env
# .env 파일에 GOOGLE_API_KEY 입력

# 3. 실행
# Windows
run.bat

# macOS / Linux
chmod +x run.sh
./run.sh
```

브라우저에서 http://localhost:8080/app 으로 접속합니다.

### 수동 설치

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate

pip install -r backend/requirements.txt
cd backend
python -m uvicorn main:app --reload --host 0.0.0.0 --port 8080
```

## Project Structure

```
voca-trainer/
├── backend/
│   ├── main.py              # FastAPI 앱 엔트리포인트
│   ├── models.py            # SQLAlchemy 모델
│   ├── database.py          # DB 설정
│   ├── routers/
│   │   ├── words.py         # 단어 CRUD
│   │   ├── quiz.py          # 퀴즈 생성 (7종)
│   │   ├── review.py        # SRS 복습
│   │   ├── upload.py        # 문서 업로드
│   │   ├── daily.py         # 일일 배치
│   │   ├── gamification.py  # XP / 배지
│   │   ├── tts.py           # TTS 음성
│   │   └── settings.py      # 설정 / 내보내기
│   ├── services/
│   │   ├── gemini_service.py    # Google Gemini AI
│   │   ├── srs_scheduler.py     # SM-2 / FSRS
│   │   ├── tts_service.py       # Edge-TTS
│   │   ├── pdf_parser.py        # 문서 파싱
│   │   ├── word_extractor.py    # 단어 추출
│   │   └── obsidian_service.py  # Obsidian 내보내기
│   └── tests/               # 테스트 (91개)
├── frontend/
│   ├── index.html
│   ├── app.js
│   └── styles.css
├── run.bat                  # Windows 실행 스크립트
├── run.sh                   # macOS / Linux 실행 스크립트
└── .env.example             # 환경변수 예시
```

## API

서버 실행 후 http://localhost:8080/docs 에서 Swagger UI로 전체 API 문서를 확인할 수 있습니다.

## License

MIT
