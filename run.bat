@echo off
chcp 65001 > nul
title Vocabulary Trainer

echo ========================================
echo   AI 기반 외국어 단어 학습 시스템
echo   Vocabulary Trainer v1.0
echo ========================================
echo.

cd /d "%~dp0"

:: Check if virtual environment exists
if not exist "venv" (
    echo [1/4] 가상환경 생성 중...
    python -m venv venv
)

:: Activate virtual environment
echo [2/4] 가상환경 활성화...
call venv\Scripts\activate.bat

:: Install dependencies
echo [3/4] 의존성 설치 중...
pip install -r backend\requirements.txt -q

:: Download spaCy model if needed
:: Skipped due to compatibility issues
:: python -c "import spacy; spacy.load('en_core_web_sm')" 2>nul || (
::     echo spaCy 영어 모델 다운로드 중...
::     python -m spacy download en_core_web_sm
:: )

:: Start the server
echo [4/4] 서버 시작...
echo.
echo ----------------------------------------
echo   서버 주소: http://localhost:8080
echo   웹 UI:     http://localhost:8080/app
echo   종료:      Ctrl+C
echo ----------------------------------------
echo.

cd backend
start http://localhost:8080/app
python -m uvicorn main:app --reload --host 0.0.0.0 --port 8080

pause
