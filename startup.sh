#!/bin/bash
# Book Translator — бүгдийг нэг командаар ажиллуулна

set -e

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  Монгол Номын Орчуулагч — Эхлүүлж байна"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# 1. Python deps
echo ""
echo "▶ Python хамаарлуудыг суулгаж байна..."
cd python
pip install -r requirements.txt --quiet

# 2. Font татах
echo "▶ Монгол фонт шалгаж байна..."
python download_font.py

# 3. .env шалгах
if [ -z "$ANTHROPIC_API_KEY" ]; then
  if [ -f "../.env.local" ]; then
    export $(cat ../.env.local | grep -v '^#' | xargs)
    echo "▶ .env.local-аас API key уншлаа"
  else
    echo "⚠️  ANTHROPIC_API_KEY тохируулагдаагүй байна!"
    echo "   .env.local файл үүсгэж ANTHROPIC_API_KEY=sk-ant-... гэж бичнэ үү"
    exit 1
  fi
fi

# 4. Python сервис background-д
echo "▶ Python API сервис эхлүүлж байна (port 8000)..."
uvicorn main:app --host 0.0.0.0 --port 8000 --reload &
PYTHON_PID=$!

# 5. Next.js
echo "▶ Next.js эхлүүлж байна (port 3000)..."
cd ..
npm install --silent
NEXT_PUBLIC_PYTHON_API=http://localhost:8000 npm run dev &
NEXT_PID=$!

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  ✓ Аппликейшн ажиллаж байна!"
echo "  → http://localhost:3000"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# Cleanup on Ctrl+C
trap "kill $PYTHON_PID $NEXT_PID 2>/dev/null; echo 'Зогсоолоо.'; exit 0" INT TERM

wait
