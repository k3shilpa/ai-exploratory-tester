export default function URLInput({ url, setUrl, onRun, isRunning, error }) {
  return (
    <div className="url-card">
      <div className="url-card-header">
        <h2 className="url-card-title">Target Website</h2>
        <p className="url-card-desc">
          Enter a URL to begin AI-powered exploratory testing. We'll extract all interactive elements and generate test cases automatically.
        </p>
      </div>

      <div className="url-input-row">
        <div className="url-input-wrap">
          <span className="url-prefix">🌐</span>
          <input
            type="url"
            className={`url-input ${error ? "url-input--error" : ""}`}
            placeholder="https://example.com"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && !isRunning && onRun()}
            disabled={isRunning}
          />
        </div>

        <button
          className={`run-btn ${isRunning ? "run-btn--running" : ""}`}
          onClick={onRun}
          disabled={isRunning || !url.trim()}
        >
          {isRunning ? (
            <>
              <span className="spinner" />
              Running...
            </>
          ) : (
            <>
              <span>▶</span>
              Run Tests
            </>
          )}
        </button>
      </div>

      {error && (
        <p className="url-error">⚠️ {error}</p>
      )}

      <div className="url-badges">
        {["Playwright", "Groq LLaMA3", "RAG", "Gauge", "PDF Report"].map((badge) => (
          <span key={badge} className="badge">{badge}</span>
        ))}
      </div>

      <style>{`
        .url-card {
          background: var(--surface);
          border: 1px solid var(--border);
          border-radius: 16px;
          padding: 28px;
          position: relative;
          overflow: hidden;
        }
        .url-card::before {
          content: '';
          position: absolute; top: 0; left: 0; right: 0; height: 2px;
          background: linear-gradient(90deg, var(--accent), var(--accent2), transparent);
        }

        .url-card-header { margin-bottom: 20px; }
        .url-card-title { font-size: 18px; font-weight: 700; color: white; margin-bottom: 6px; }
        .url-card-desc { font-size: 13px; color: var(--text2); line-height: 1.5; }

        .url-input-row { display: flex; gap: 12px; align-items: stretch; }
        .url-input-wrap {
          flex: 1; display: flex; align-items: center;
          background: var(--surface2);
          border: 1px solid var(--border);
          border-radius: 10px;
          padding: 0 14px;
          transition: border-color 0.2s;
        }
        .url-input-wrap:focus-within { border-color: var(--accent); box-shadow: 0 0 0 3px rgba(99,102,241,0.15); }
        .url-prefix { font-size: 18px; margin-right: 10px; opacity: 0.7; }
        .url-input {
          flex: 1; background: transparent; border: none; outline: none;
          color: var(--text); font-family: var(--mono); font-size: 14px;
          padding: 14px 0;
        }
        .url-input::placeholder { color: var(--text3); }
        .url-input:disabled { opacity: 0.5; }
        .url-input--error { border-color: var(--red) !important; }

        .run-btn {
          display: flex; align-items: center; gap: 8px;
          background: linear-gradient(135deg, var(--accent), var(--accent2));
          color: white; border: none; border-radius: 10px;
          padding: 14px 24px; font-family: var(--font);
          font-size: 14px; font-weight: 700; cursor: pointer;
          transition: all 0.2s; white-space: nowrap;
          box-shadow: 0 4px 20px rgba(99,102,241,0.3);
        }
        .run-btn:hover:not(:disabled) { transform: translateY(-1px); box-shadow: 0 6px 28px rgba(99,102,241,0.4); }
        .run-btn:disabled { opacity: 0.6; cursor: not-allowed; transform: none; }
        .run-btn--running { background: linear-gradient(135deg, #374151, #4b5563); box-shadow: none; }

        .spinner {
          width: 14px; height: 14px; border-radius: 50%;
          border: 2px solid rgba(255,255,255,0.3);
          border-top-color: white;
          animation: spin 0.8s linear infinite;
        }
        @keyframes spin { to { transform: rotate(360deg); } }

        .url-error { color: var(--red); font-size: 12px; margin-top: 8px; font-family: var(--mono); }

        .url-badges { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 16px; }
        .badge {
          background: rgba(99,102,241,0.1); color: var(--accent);
          border: 1px solid rgba(99,102,241,0.25);
          border-radius: 100px; padding: 4px 12px;
          font-size: 11px; font-weight: 600; letter-spacing: 0.04em;
        }
      `}</style>
    </div>
  );
}
