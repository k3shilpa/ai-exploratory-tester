import { useEffect, useRef } from "react";

const STAGE_COLORS = {
  extract: "#38bdf8",
  generate: "#a78bfa",
  convert: "#fb923c",
  execute: "#4ade80",
  report: "#f472b6",
  error: "#f87171",
};

export default function ExecutionLog({ logs, isRunning }) {
  const logEndRef = useRef(null);

  useEffect(() => {
    logEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [logs]);

  return (
    <div className="log-panel">
      <div className="log-header">
        <div className="log-title-row">
          <span className="log-title">Execution Log</span>
          {isRunning && (
            <span className="log-live">
              <span className="live-dot" /> LIVE
            </span>
          )}
        </div>
        <span className="log-count">{logs.length} events</span>
      </div>

      <div className="log-body">
        {logs.length === 0 && (
          <div className="log-empty">
            <span>⏳</span>
            <p>Waiting for pipeline to start...</p>
          </div>
        )}

        {logs.map((log) => (
          <div key={log.id} className={`log-entry ${log.error ? "log-entry--error" : ""}`}>
            <span className="log-time">{log.timestamp}</span>
            <span
              className="log-stage"
              style={{ color: STAGE_COLORS[log.stage] || "#94a3b8" }}
            >
              [{log.stage}]
            </span>
            <span className="log-msg">{log.message}</span>
          </div>
        ))}

        <div ref={logEndRef} />
      </div>

      <style>{`
        .log-panel {
          background: var(--surface);
          border: 1px solid var(--border);
          border-radius: 16px;
          overflow: hidden;
          display: flex;
          flex-direction: column;
          height: 480px;
        }

        .log-header {
          padding: 14px 18px;
          border-bottom: 1px solid var(--border);
          background: var(--surface2);
          display: flex;
          align-items: center;
          justify-content: space-between;
          flex-shrink: 0;
        }

        .log-title-row { display: flex; align-items: center; gap: 10px; }
        .log-title { font-size: 13px; font-weight: 700; color: var(--text); }
        .log-live {
          display: flex; align-items: center; gap: 5px;
          background: rgba(239,68,68,0.15); color: #f87171;
          border: 1px solid rgba(239,68,68,0.3);
          border-radius: 100px; padding: 2px 8px;
          font-size: 10px; font-weight: 700; letter-spacing: 0.08em;
        }
        .live-dot {
          width: 6px; height: 6px; border-radius: 50%;
          background: #f87171;
          animation: blink 1s ease-in-out infinite;
        }
        @keyframes blink { 0%, 100% { opacity: 1; } 50% { opacity: 0; } }

        .log-count { font-size: 11px; color: var(--text3); font-family: var(--mono); }

        .log-body {
          flex: 1;
          overflow-y: auto;
          padding: 12px;
          display: flex;
          flex-direction: column;
          gap: 4px;
          scrollbar-width: thin;
          scrollbar-color: var(--border) transparent;
        }

        .log-empty {
          flex: 1; display: flex; flex-direction: column;
          align-items: center; justify-content: center;
          color: var(--text3); gap: 8px;
          font-size: 13px; font-family: var(--mono);
        }
        .log-empty span { font-size: 28px; opacity: 0.5; }

        .log-entry {
          display: flex; align-items: baseline; gap: 8px;
          font-family: var(--mono); font-size: 11px;
          line-height: 1.5; padding: 3px 6px;
          border-radius: 4px;
          animation: fadeIn 0.2s ease;
        }
        @keyframes fadeIn { from { opacity: 0; transform: translateX(-4px); } to { opacity: 1; transform: none; } }

        .log-entry--error { background: rgba(239,68,68,0.08); }
        .log-entry:hover { background: rgba(255,255,255,0.03); }

        .log-time { color: var(--text3); flex-shrink: 0; font-size: 10px; }
        .log-stage { flex-shrink: 0; font-weight: 500; font-size: 10px; }
        .log-msg { color: var(--text); word-break: break-word; }
        .log-entry--error .log-msg { color: #f87171; }
      `}</style>
    </div>
  );
}
