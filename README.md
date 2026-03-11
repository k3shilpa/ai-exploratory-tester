# 🤖 AI-Driven Automated Exploratory Testing
> Powered by Groq + RAG + Gauge + Playwright

---

## 📐 Architecture Overview

```
User Input (URL)
     │
     ▼
[Web Extractor]  ──── Playwright + BeautifulSoup
     │                Extract: inputs, forms, buttons, nav links
     │
     ▼
extracted_elements.json
     │
     ▼
[RAG + Groq AI]  ──── ChromaDB + LangChain + Groq LLaMA3
     │                Generate human-like test cases
     │
     ▼
testcases.json
     │
     ▼
[Converter]  ──── JSON → .spec + step_impl.py (auto-generated)
     │
     ▼
gauge_project/specs/*.spec
gauge_project/step_impl/step_impl.py
     │
     ▼
[Gauge Runner]  ──── gauge run specs
     │
     ▼
[Results + PDF Report]  ──── AI-generated summary
```

---

## 🛠️ Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React 18 + Vite + Tailwind CSS |
| Backend | FastAPI + Python 3.11 |
| Web Extraction | Playwright + BeautifulSoup4 |
| AI / LLM | Groq API (LLaMA3-70B) |
| RAG | LangChain + ChromaDB |
| Test Framework | Gauge + getgauge/python |
| Browser Automation | Playwright (in step_impl) |
| PDF Reports | ReportLab |
| Real-time Comms | WebSocket (FastAPI) |

---

## ⚙️ Prerequisites

- Python 3.11+
- Node.js 18+
- Java 11+ (required by Gauge)
- Gauge CLI

### Install Gauge CLI
```bash
# macOS
brew install gauge

# Linux
curl -SsL https://downloads.gauge.org/stable | sh

# Windows (Chocolatey)
choco install gauge
```

### Install Gauge Python Plugin
```bash
gauge install python
gauge install html-report
gauge install screenshot
```

---

## 🚀 Setup Guide

### 1. Clone & Enter Project
```bash
cd ai-exploratory-tester
```

### 2. Create Python Virtual Environment
```bash
python -m venv venv

# Activate (Linux/macOS)
source venv/bin/activate

# Activate (Windows)
venv\Scripts\activate
```

### 3. Install Backend Dependencies
```bash
pip install -r backend/requirements.txt
playwright install chromium
```

### 4. Install Frontend Dependencies
```bash
cd frontend
npm install
cd ..
```

### 5. Configure Environment Variables
```bash
cp .env.example .env
# Edit .env and add your GROQ_API_KEY
```

### 6. Initialize Gauge Project
```bash
cd gauge_project
gauge init python
cd ..
```

### 7. Run the Application

**Terminal 1 — Backend:**
```bash
source venv/bin/activate
uvicorn backend.main:app --reload --port 8000
```

**Terminal 2 — Frontend:**
```bash
cd frontend
npm run dev
```

Open: http://localhost:5173

---

## 📁 Project Structure

```
ai-exploratory-tester/
├── backend/
│   ├── main.py                    # FastAPI app + WebSocket
│   ├── extractor/
│   │   ├── __init__.py
│   │   └── web_extractor.py       # Playwright + BS4 extraction
│   ├── ai/
│   │   ├── __init__.py
│   │   ├── rag_engine.py          # ChromaDB + LangChain RAG
│   │   └── testcase_generator.py  # Groq API test generation
│   ├── converter/
│   │   ├── __init__.py
│   │   ├── json_to_spec.py        # JSON → Gauge .spec files
│   │   └── spec_to_impl.py        # .spec → step_impl.py
│   ├── executor/
│   │   ├── __init__.py
│   │   └── gauge_runner.py        # gauge run specs + parse results
│   ├── reporter/
│   │   ├── __init__.py
│   │   └── pdf_generator.py       # ReportLab PDF report
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── main.jsx
│   │   └── components/
│   │       ├── URLInput.jsx
│   │       ├── BrowserPreview.jsx
│   │       ├── ExecutionLog.jsx
│   │       ├── ResultsDashboard.jsx
│   │       └── DeploymentStatus.jsx
│   ├── package.json
│   ├── vite.config.js
│   └── index.html
├── gauge_project/
│   ├── specs/                     # Auto-generated .spec files
│   ├── step_impl/
│   │   └── step_impl.py           # Auto-generated step implementations
│   ├── env/
│   │   └── default/
│   │       └── default.properties
│   └── manifest.json
├── data/
│   ├── extracted/                 # extracted_elements.json
│   ├── testcases/                 # testcases.json
│   ├── rag_knowledge/             # RAG vector store
│   └── results/                   # Execution results JSON
├── .env.example
├── .gitignore
└── README.md
```
