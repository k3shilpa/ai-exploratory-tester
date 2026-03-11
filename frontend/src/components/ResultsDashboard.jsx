import { useEffect, useRef } from "react";

const STATUS_CONFIG = {
  deployable: {
    color: "#22c55e",
    bg: "rgba(34,197,94,0.1)",
    border: "rgba(34,197,94,0.3)",
    label: "✅ DEPLOYABLE",
    subtitle: "All critical tests passed. Ready for production.",
    emoji: "🚀",
  },
  needs_improvement: {
    color: "#f59e0b",
    bg: "rgba(245,158,11,0.1)",
    border: "rgba(245,158,11,0.3)",
    label: "⚠️ NEEDS IMPROVEMENT",
    subtitle: "Minor fixes required. Review failed scenarios below.",
    emoji: "🔧",
  },
  not_ready: {
    color: "#ef4444",
    bg: "rgba(239,68,68,0.1)",
    border: "rgba(239,68,68,0.3)",
    label: "❌ NOT READY",
    subtitle: "Significant failures detected. Not suitable for deployment.",
    emoji: "🛑",
  },
};

function DonutChart({ passed, failed, skipped, total }) {
  const canvasRef = useRef(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || total === 0) return;

    const ctx = canvas.getContext("2d");
    const cx = canvas.width / 2;
    const cy = canvas.height / 2;
    const r = 70;
    const innerR = 45;

    const segments = [
      { value: passed, color: "#22c55e" },
      { value: failed, color: "#ef4444" },
      { value: skipped, color: "#6b7280" },
    ].filter((s) => s.value > 0);

    ctx.clearRect(0, 0, canvas.width, canvas.height);

    let startAngle = -Math.PI / 2;
    for (const seg of segments) {
      const angle = (seg.value / total) * Math.PI * 2;
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.arc(cx, cy, r, startAngle, startAngle + angle);
      ctx.closePath();
      ctx.fillStyle = seg.color;
      ctx.fill();
      startAngle += angle;
    }

    // Inner circle cutout
    ctx.beginPath();
    ctx.arc(cx, cy, innerR, 0, Math.PI * 2);
    ctx.fillStyle = "#0d0d1f";
    ctx.fill();
  }, [passed, failed, skipped, total]);

  return (
    <div className="donut-wrap">
      <canvas ref={canvasRef} width={160} height={160} />
      <div className="donut-center">
        <span className="donut-pct">{Math.round((passed / Math.max(total, 1)) * 100)}%</span>
        <span className="donut-label">pass rate</span>
      </div>
    </div>
  );
}

function BarMetric({ label, value, max, color }) {
  const pct = Math.round((value / Math.max(max, 1)) * 100);
  return (
    <div className="bar-metric">
      <div className="bar-metric-top">
        <span className="bar-label">{label}</span>
        <span className="bar-value" style={{ color }}>{value}</span>
      </div>
      <div className="bar-track">
        <div
          className="bar-fill"
          style={{ width: `${pct}%`, background: color }}
        />
      </div>
    </div>
  );
}

export default function ResultsDashboard({ results, onDownload }) {
  const status = STATUS_CONFIG[results.deployment_status] || STATUS_CONFIG.not_ready;
  const { total = 0, passed = 0, failed = 0, skipped = 0, failed_scenarios = [] } = results;

  return (
    <div className="results-panel">
      <div className="results-header">
        <span className="results-title">Test Results</span>
        <button className="download-btn" onClick={onDownload}>
          ↓ PDF Report
        </button>
      </div>

      {/* Deployment Status */}
      <div
        className="status-banner"
        style={{
          background: status.bg,
          border: `1px solid ${status.border}`,
          color: status.color,
        }}
      >
        <span className="status-emoji">{status.emoji}</span>
        <div>
          <p className="status-label">{status.label}</p>
          <p className="status-subtitle">{status.subtitle}</p>
        </div>
      </div>

      {/* Chart + Metrics */}
      <div className="chart-section">
        <DonutChart passed={passed} failed={failed} skipped={skipped} total={total} />
        <div className="metrics">
          <BarMetric label="Passed" value={passed} max={total} color="#22c55e" />
          <BarMetric label="Failed" value={failed} max={total} color="#ef4444" />
          <BarMetric label="Skipped" value={skipped} max={total} color="#6b7280" />
        </div>
      </div>

      {/* Pass Rate Gauge */}
      <div className="rate-card">
        <div className="rate-row">
          <span className="rate-label">Pass Rate</span>
          <span
            className="rate-value"
            style={{
              color:
                results.pass_rate >= 90
                  ? "#22c55e"
                  : results.pass_rate >= 80
                  ? "#f59e0b"
                  : "#ef4444",
            }}
          >
            {results.pass_rate}%
          </span>
        </div>
        <div className="rate-track">
          <div
            className="rate-fill"
            style={{
              width: `${results.pass_rate}%`,
              background:
                results.pass_rate >= 90
                  ? "linear-gradient(90deg, #16a34a, #22c55e)"
                  : results.pass_rate >= 80
                  ? "linear-gradient(90deg, #d97706, #f59e0b)"
                  : "linear-gradient(90deg, #dc2626, #ef4444)",
            }}
          />
          <div className="rate-marker" style={{ left: "90%" }} title="Deploy threshold 90%" />
          <div className="rate-marker" style={{ left: "80%" }} title="Minor fixes threshold 80%" />
        </div>
        <div className="rate-thresholds">
          <span>80% — Minor fixes</span>
          <span>90% — Deployable</span>
        </div>
      </div>

      {/* Failed Scenarios */}
      {failed_scenarios.length > 0 && (
        <div className="failed-section">
          <p className="failed-title">⚠️ Failed Scenarios</p>
          <div className="failed-list">
            {failed_scenarios.slice(0, 8).map((s, i) => (
              <div key={i} className="failed-item">
                <span className="failed-dot" />
                <span className="failed-text">{s}</span>
              </div>
            ))}
            {failed_scenarios.length > 8 && (
              <p className="failed-more">+{failed_scenarios.length - 8} more in PDF report</p>
            )}
          </div>
        </div>
      )}

      <style>{`
        .results-panel {
          background: var(--surface);
          border: 1px solid var(--border);
          border-radius: 16px;
          padding: 20px;
          display: flex;
          flex-direction: column;
          gap: 16px;
          height: 480px;
          overflow-y: auto;
          scrollbar-width: thin;
          scrollbar-color: var(--border) transparent;
        }

        .results-header {
          display: flex; align-items: center; justify-content: space-between;
        }
        .results-title { font-size: 13px; font-weight: 700; color: var(--text); }

        .download-btn {
          background: rgba(99,102,241,0.15); color: var(--accent);
          border: 1px solid rgba(99,102,241,0.3);
          border-radius: 8px; padding: 6px 14px;
          font-size: 12px; font-weight: 600; cursor: pointer;
          transition: all 0.2s; font-family: var(--font);
        }
        .download-btn:hover { background: rgba(99,102,241,0.25); }

        .status-banner {
          border-radius: 10px; padding: 14px 16px;
          display: flex; align-items: center; gap: 12px;
        }
        .status-emoji { font-size: 28px; flex-shrink: 0; }
        .status-label { font-size: 13px; font-weight: 800; margin-bottom: 2px; }
        .status-subtitle { font-size: 11px; opacity: 0.8; }

        .chart-section {
          display: flex; align-items: center; gap: 16px;
        }

        .donut-wrap { position: relative; flex-shrink: 0; }
        .donut-center {
          position: absolute; inset: 0;
          display: flex; flex-direction: column;
          align-items: center; justify-content: center;
        }
        .donut-pct { font-size: 22px; font-weight: 800; color: var(--text); line-height: 1; }
        .donut-label { font-size: 9px; color: var(--text3); font-family: var(--mono); margin-top: 2px; }

        .metrics { flex: 1; display: flex; flex-direction: column; gap: 10px; }

        .bar-metric { display: flex; flex-direction: column; gap: 4px; }
        .bar-metric-top { display: flex; justify-content: space-between; align-items: center; }
        .bar-label { font-size: 11px; color: var(--text2); font-family: var(--mono); }
        .bar-value { font-size: 13px; font-weight: 700; font-family: var(--mono); }
        .bar-track { height: 6px; background: var(--surface2); border-radius: 100px; overflow: hidden; }
        .bar-fill { height: 100%; border-radius: 100px; transition: width 0.8s ease; }

        .rate-card {
          background: var(--surface2);
          border: 1px solid var(--border);
          border-radius: 10px; padding: 14px;
        }
        .rate-row { display: flex; justify-content: space-between; margin-bottom: 8px; }
        .rate-label { font-size: 12px; color: var(--text2); font-family: var(--mono); }
        .rate-value { font-size: 20px; font-weight: 800; }
        .rate-track {
          height: 10px; background: var(--border);
          border-radius: 100px; position: relative; overflow: visible; margin-bottom: 6px;
        }
        .rate-fill { height: 100%; border-radius: 100px; transition: width 1s ease; }
        .rate-marker {
          position: absolute; top: -3px; width: 2px; height: 16px;
          background: rgba(255,255,255,0.3); border-radius: 1px;
        }
        .rate-thresholds {
          display: flex; justify-content: space-between;
          font-size: 9px; color: var(--text3); font-family: var(--mono);
        }

        .failed-section { }
        .failed-title { font-size: 12px; font-weight: 700; color: #f87171; margin-bottom: 8px; }
        .failed-list { display: flex; flex-direction: column; gap: 4px; }
        .failed-item {
          display: flex; align-items: flex-start; gap: 8px;
          padding: 6px 8px;
          background: rgba(239,68,68,0.06);
          border: 1px solid rgba(239,68,68,0.15);
          border-radius: 6px;
        }
        .failed-dot {
          width: 6px; height: 6px; border-radius: 50%;
          background: #ef4444; flex-shrink: 0; margin-top: 4px;
        }
        .failed-text { font-size: 10px; color: var(--text2); font-family: var(--mono); line-height: 1.4; }
        .failed-more { font-size: 10px; color: var(--text3); font-family: var(--mono); text-align: center; padding: 4px; }
      `}</style>
    </div>
  );
}
