#!/bin/bash

echo "========================================"
echo "  AI 기반 외국어 단어 학습 시스템"
echo "  Vocabulary Trainer v1.0"
echo "========================================"
echo ""

# Move to script directory
cd "$(dirname "$0")"

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "[1/4] 가상환경 생성 중..."
    python3 -m venv venv
fi

# Activate virtual environment
echo "[2/4] 가상환경 활성화..."
source venv/bin/activate

# Install dependencies
echo "[3/4] 의존성 설치 중..."
pip install -r backend/requirements.txt -q

# Start the server
echo "[4/4] 서버 시작..."
echo ""
echo "----------------------------------------"
echo "  서버 주소: http://localhost:8080"
echo "  웹 UI:     http://localhost:8080/app"
echo "  종료:      Ctrl+C"
echo "----------------------------------------"
echo ""

cd backend

# Open browser (macOS: open, Linux: xdg-open)
if command -v open &> /dev/null; then
    open http://localhost:8080/app
elif command -v xdg-open &> /dev/null; then
    xdg-open http://localhost:8080/app
fi

python -m uvicorn main:app --reload --host 0.0.0.0 --port 8080
