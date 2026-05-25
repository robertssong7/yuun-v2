#!/usr/bin/env bash
# Yuun v2 — Local Dev Run Script
# Starts both the backend (FastAPI) and frontend (Next.js) servers locally against Supabase.

set -euo pipefail

# 1. Environment Variable Audit
echo "🔍 Auditing environment configuration..."

# Load .env file if it exists at the repo root
if [ -f .env ]; then
  echo "📖 Loading .env file..."
  export $(grep -v '^#' .env | xargs)
fi

MISSING_ENV=0
for var in SUPABASE_URL SUPABASE_SERVICE_KEY TOKENROUTER_API_KEY PILOT_ACCESS_TOKEN; do
  if [ -z "${!var:-}" ]; then
    echo "❌ Error: $var environment variable is missing!"
    MISSING_ENV=1
  fi
done

if [ "$MISSING_ENV" -eq 1 ]; then
  echo ""
  echo "👉 Please set these variables in your shell or create a '.env' file at the repo root."
  exit 1
fi

echo "✅ Environment audit passed successfully."
echo "🚀 Starting Yuun v2 local servers..."

# Function to clean up background processes on exit
cleanup() {
  echo ""
  echo "🧹 Shutting down servers..."
  kill 0
}
trap cleanup EXIT

# 2. Start Backend
echo "🐍 Starting backend (FastAPI) on port 8000..."
cd backend
if [ -d .venv ]; then
  source .venv/bin/activate
fi
uvicorn app.main:app --port 8000 &
cd ..

# 3. Start Frontend
echo "⚛️ Starting frontend (Next.js) on port 3000..."
cd frontend
pnpm dev &
cd ..

# Keep script running to maintain child processes
wait
