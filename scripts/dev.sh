#!/bin/bash
echo "=== LACE Development Server ==="
echo "Starting backend (FastAPI) on port 8000..."
cd /home/runner/workspace/backend
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload &
BACKEND_PID=$!

echo "Starting frontend (Next.js) on port 5000..."
cd /home/runner/workspace/frontend
npm run dev &
FRONTEND_PID=$!

echo ""
echo "Backend PID: $BACKEND_PID (http://0.0.0.0:8000)"
echo "Frontend PID: $FRONTEND_PID (http://0.0.0.0:5000)"
echo ""
echo "Press Ctrl+C to stop both servers."

trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; exit" INT TERM
wait
