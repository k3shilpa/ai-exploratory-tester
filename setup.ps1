#!/bin/bash
# ─────────────────────────────────────────────────────────────────
# GaugeAI Quick Start Script
# Run this ONCE to set up the complete environment
# ─────────────────────────────────────────────────────────────────

set -e

echo ""
echo "⚡ GaugeAI — Exploratory Testing Engine Setup"
echo "═══════════════════════════════════════════════"
echo ""

# 1. Check Python
if ! command -v python3 &>/dev/null; then
  echo "❌ Python 3 not found. Install Python 3.11+ first."
  exit 1
fi
echo "✅ Python: $(python3 --version)"

# 2. Check Node
if ! command -v node &>/dev/null; then
  echo "❌ Node.js not found. Install Node 18+ first."
  exit 1
fi
echo "✅ Node: $(node --version)"

# 3. Check Gauge
if ! command -v gauge &>/dev/null; then
  echo "⚠️  Gauge CLI not found."
  echo "   macOS: brew install gauge"
  echo "   Linux: curl -SsL https://downloads.gauge.org/stable | sh"
  echo "   Continuing setup anyway..."
else
  echo "✅ Gauge: $(gauge version | head -1)"
  # Install Gauge plugins
  echo "📦 Installing Gauge plugins..."
  gauge install python 2>/dev/null || true
  gauge install html-report 2>/dev/null || true
  gauge install screenshot 2>/dev/null || true
fi

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "🐍 Setting up Python virtual environment..."
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

python3 -m venv venv
source venv/bin/activate

echo "📦 Installing Python dependencies..."
pip install --upgrade pip -q
pip install -r backend/requirements.txt -q
echo "✅ Python packages installed"

echo "🎭 Installing Playwright browsers..."
playwright install chromium
echo "✅ Playwright ready"

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "📦 Setting up Frontend..."
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

cd frontend
npm install -q
cd ..
echo "✅ Frontend dependencies installed"

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "🔑 Environment Configuration"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

if [ ! -f .env ]; then
  cp .env.example .env
  echo ""
  echo "⚠️  .env file created. IMPORTANT: Add your Groq API key!"
  echo "   Edit .env and set: GROQ_API_KEY=your_key_here"
  echo "   Get your key at: https://console.groq.com"
  echo ""
else
  echo "✅ .env already exists"
fi

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "✅ Setup Complete!"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "To start the application:"
echo ""
echo "  Terminal 1 (Backend):"
echo "    source venv/bin/activate"
echo "    uvicorn backend.main:app --reload --port 8000"
echo ""
echo "  Terminal 2 (Frontend):"
echo "    cd frontend && npm run dev"
echo ""
echo "  Then open: http://localhost:5173"
echo ""
