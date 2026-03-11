import { useState, useEffect, useRef, useCallback } from "react";
import URLInput from "./components/URLInput";
import ExecutionLog from "./components/ExecutionLog";
import ResultsDashboard from "./components/ResultsDashboard";
import PipelineProgress from "./components/PipelineProgress";

const BACKEND_HOST = `${window.location.hostname}:8000`;
const WS_URL  = `ws://${BACKEND_HOST}/ws`;
const API_URL = `http://${BACKEND_HOST}`;

const STAGES = [
  { id: "extract",  label: "Extract",     icon: "🔍", desc: "Scanning page elements" },
  { id: "generate", label: "AI Generate", icon: "🧠", desc: "Creating test cases" },
  { id: "convert",  label: "Convert",     icon: "📝", desc: "Building Gauge specs" },
  { id: "execute",  label: "Execute",     icon: "🚀", desc: "Running gauge tests" },
  { id: "report",   label: "Report",      icon: "📊", desc: "Generating PDF report" },
];

export default function App() {
  const [url, setUrl]                         = useState("");
  const [isRunning, setIsRunning]             = useState(false);
  const [logs, setLogs]                       = useState([]);
  const [currentStage, setCurrentStage]       = useState(null);
  const [completedStages, setCompletedStages] = useState([]);
  const [results, setResults]                 = useState(null);
  const [wsConnected, setWsConnected]         = useState(false);
  const [error, setError]                     = useState(null);

  const wsRef          = useRef(null);
  const reconnectTimer = useRef(null);
  const wasRunning     = useRef(false);  // tracks if pipeline was active before disconnect

  // ── Auto-recovery: fetch latest results from disk after reconnect ───────────
  const fetchLatestResults = useCallback(async () => {
    try {
      const res = await fetch(`${API_URL}/api/results/latest`);
      if (!res.ok) return;
      const data = await res.json();
      if (data && data.total > 0) {
        setResults(data);
        // Mark all stages complete if we have results
        setCompletedStages(["extract", "generate", "convert", "execute", "report"]);
        setCurrentStage("report");
        setIsRunning(false);
        setLogs(prev => [
          ...prev,
          {
            id: Date.now(),
            stage: "report",
            message: "✅ Recovered existing results from server",
            timestamp: new Date().toLocaleTimeString(),
          }
        ]);
      }
    } catch {
      // No results yet — that's fine
    }
  }, []);

  const handleWSMessage = useCallback((msg) => {
    if (msg.type === "ping") return;

    const { stage, message, data, error: isError } = msg;

    setLogs((prev) => [
      ...prev,
      {
        id:        Date.now() + Math.random(),
        stage,
        message,
        data,
        error:     isError,
        timestamp: new Date().toLocaleTimeString(),
      },
    ]);

    if (stage && stage !== "error") {
      setCurrentStage(stage);
      if (message.startsWith("✅")) {
        setCompletedStages((prev) =>
          prev.includes(stage) ? prev : [...prev, stage]
        );
      }
    }

    if ((stage === "execute" || stage === "report") && data?.results) {
      setResults(data.results);
    }

    if (stage === "report" && message.startsWith("✅")) {
      setIsRunning(false);
      wasRunning.current = false;
    }
    if (isError || stage === "error") {
      setIsRunning(false);
      wasRunning.current = false;
      setError(message);
    }
  }, []);

  const connectWS = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) return;

    const ws = new WebSocket(WS_URL);

    ws.onopen = () => {
      setWsConnected(true);
      setError(null);
      // If pipeline was running when we disconnected, try to recover results
      if (wasRunning.current) {
        setTimeout(fetchLatestResults, 2000);
      }
    };

    ws.onclose = () => {
      setWsConnected(false);
      clearTimeout(reconnectTimer.current);
      reconnectTimer.current = setTimeout(connectWS, 3000);
    };

    ws.onerror = () => {
      setWsConnected(false);
    };

    ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data);
        handleWSMessage(msg);
      } catch {
        console.warn("Non-JSON WebSocket frame:", event.data);
      }
    };

    wsRef.current = ws;
  }, [handleWSMessage, fetchLatestResults]);

  useEffect(() => {
    connectWS();
    return () => {
      clearTimeout(reconnectTimer.current);
      wsRef.current?.close();
    };
  }, [connectWS]);

  const handleRun = async () => {
    if (!url.trim()) return;
    if (!url.startsWith("http")) {
      setError("URL must start with http:// or https://");
      return;
    }

    setIsRunning(true);
    wasRunning.current = true;
    setLogs([]);
    setCompletedStages([]);
    setCurrentStage(null);
    setResults(null);
    setError(null);

    try {
      const res = await fetch(`${API_URL}/api/run-full-pipeline`, {
        method:  "POST",
        headers: { "Content-Type": "application/json" },
        body:    JSON.stringify({ url }),
      });

      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || "Pipeline failed to start");
      }
    } catch (e) {
      setError(e.message);
      setIsRunning(false);
      wasRunning.current = false;
    }
  };

  // ── Manual "Check for results" button handler ────────────────────────────
  const handleCheckResults = async () => {
    await fetchLatestResults();
  };

  const handleDownloadReport = () => {
    window.open(`${API_URL}/api/download/report`, "_blank");
  };

  return (
    <div className="app-root">
      <div className="bg-grid" />
      <div className="bg-glow" />

      <header className="header">
        <div className="header-inner">
          <div className="logo">
            <span className="logo-icon">⚡</span>
            <div>
              <h1 className="logo-title">GaugeAI</h1>
              <p className="logo-sub">Exploratory Testing Engine</p>
            </div>
          </div>
          <div className="header-right">
            {/* Manual recovery button — shown when pipeline appears stuck */}
            {isRunning && (
              <button className="recover-btn" onClick={handleCheckResults} title="Check if results are already on the server">
                🔄 Check for Results
              </button>
            )}
            <div className="ws-status">
              <span className={`ws-dot ${wsConnected ? "connected" : "disconnected"}`} />
              <span className="ws-label">{wsConnected ? "Connected" : "Reconnecting..."}</span>
            </div>
          </div>
        </div>
      </header>

      <main className="main">
        <URLInput
          url={url}
          setUrl={setUrl}
          onRun={handleRun}
          isRunning={isRunning}
          error={error}
        />

        {(isRunning || completedStages.length > 0) && (
          <PipelineProgress
            stages={STAGES}
            currentStage={currentStage}
            completedStages={completedStages}
            isRunning={isRunning}
          />
        )}

        {(logs.length > 0 || results) && (
          <div className="two-col">
            <ExecutionLog logs={logs} isRunning={isRunning} />
            {results && (
              <ResultsDashboard
                results={results}
                onDownload={handleDownloadReport}
              />
            )}
          </div>
        )}
      </main>

      <style>{`
        @import url('https://fonts.googleapis.com/css2?family=Syne:wght@400;600;700;800&family=DM+Mono:wght@400;500&display=swap');

        *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

        :root {
          --bg: #06060f;
          --surface: #0d0d1f;
          --surface2: #12122a;
          --border: #1e1e3f;
          --accent: #6366f1;
          --accent2: #8b5cf6;
          --green: #22c55e;
          --yellow: #f59e0b;
          --red: #ef4444;
          --text: #e2e8f0;
          --text2: #94a3b8;
          --text3: #475569;
          --font: 'Syne', sans-serif;
          --mono: 'DM Mono', monospace;
        }

        body { background: var(--bg); color: var(--text); font-family: var(--font); }
        .app-root { min-height: 100vh; position: relative; overflow-x: hidden; }

        .bg-grid {
          position: fixed; inset: 0; z-index: 0;
          background-image:
            linear-gradient(rgba(99,102,241,0.04) 1px, transparent 1px),
            linear-gradient(90deg, rgba(99,102,241,0.04) 1px, transparent 1px);
          background-size: 40px 40px;
        }
        .bg-glow {
          position: fixed; top: -200px; left: 50%; transform: translateX(-50%);
          width: 800px; height: 600px; border-radius: 50%;
          background: radial-gradient(ellipse, rgba(99,102,241,0.12) 0%, transparent 70%);
          pointer-events: none; z-index: 0;
        }

        .header {
          position: sticky; top: 0; z-index: 50;
          background: rgba(6,6,15,0.85);
          backdrop-filter: blur(20px);
          border-bottom: 1px solid var(--border);
        }
        .header-inner {
          max-width: 1200px; margin: 0 auto;
          padding: 16px 24px;
          display: flex; align-items: center; justify-content: space-between;
        }
        .header-right { display: flex; align-items: center; gap: 16px; }

        .logo { display: flex; align-items: center; gap: 12px; }
        .logo-icon { font-size: 28px; filter: drop-shadow(0 0 12px #6366f1); }
        .logo-title { font-size: 22px; font-weight: 800; color: white; line-height: 1; }
        .logo-sub { font-size: 11px; color: var(--text3); letter-spacing: 0.05em; margin-top: 2px; }

        .recover-btn {
          background: rgba(99,102,241,0.15);
          border: 1px solid var(--accent);
          color: var(--accent);
          padding: 6px 14px;
          border-radius: 8px;
          font-size: 12px;
          font-family: var(--mono);
          cursor: pointer;
          transition: background 0.2s;
        }
        .recover-btn:hover { background: rgba(99,102,241,0.3); }

        .ws-status { display: flex; align-items: center; gap: 6px; }
        .ws-dot { width: 8px; height: 8px; border-radius: 50%; transition: background 0.3s; }
        .ws-dot.connected    { background: var(--green); box-shadow: 0 0 8px var(--green); }
        .ws-dot.disconnected { background: var(--red); }
        .ws-label { font-size: 12px; color: var(--text2); font-family: var(--mono); }

        .main {
          max-width: 1200px; margin: 0 auto;
          padding: 32px 24px;
          position: relative; z-index: 1;
        }

        .two-col {
          display: grid;
          grid-template-columns: 1fr 1fr;
          gap: 20px;
          margin-top: 20px;
        }
        @media (max-width: 900px) { .two-col { grid-template-columns: 1fr; } }
      `}</style>
    </div>
  );
}