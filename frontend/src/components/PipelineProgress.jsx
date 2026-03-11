export default function PipelineProgress({ stages, currentStage, completedStages, isRunning }) {
  const getStageStatus = (stageId) => {
    if (completedStages.includes(stageId)) return "done";
    if (currentStage === stageId) return "active";
    return "pending";
  };

  return (
    <div className="pipeline-wrap">
      <div className="pipeline-stages">
        {stages.map((stage, i) => {
          const status = getStageStatus(stage.id);
          return (
            <div key={stage.id} className="stage-item">
              <div className={`stage-node ${status}`}>
                <span className="stage-icon">
                  {status === "done" ? "✓" : stage.icon}
                </span>
                {status === "active" && <span className="pulse-ring" />}
              </div>
              <div className="stage-info">
                <p className="stage-label">{stage.label}</p>
                <p className="stage-desc">
                  {status === "active" ? stage.desc : status === "done" ? "Complete" : "Waiting"}
                </p>
              </div>
              {i < stages.length - 1 && (
                <div className={`stage-connector ${completedStages.includes(stage.id) ? "done" : ""}`} />
              )}
            </div>
          );
        })}
      </div>

      <style>{`
        .pipeline-wrap {
          background: var(--surface);
          border: 1px solid var(--border);
          border-radius: 16px;
          padding: 24px;
          margin-top: 20px;
        }

        .pipeline-stages {
          display: flex;
          align-items: center;
          justify-content: space-between;
          position: relative;
        }

        .stage-item {
          display: flex;
          flex-direction: column;
          align-items: center;
          gap: 10px;
          flex: 1;
          position: relative;
        }

        .stage-node {
          width: 52px; height: 52px; border-radius: 50%;
          display: flex; align-items: center; justify-content: center;
          position: relative; transition: all 0.3s; z-index: 1;
        }

        .stage-node.pending {
          background: var(--surface2);
          border: 2px solid var(--border);
        }
        .stage-node.active {
          background: linear-gradient(135deg, var(--accent), var(--accent2));
          border: 2px solid var(--accent);
          box-shadow: 0 0 20px rgba(99,102,241,0.5);
        }
        .stage-node.done {
          background: rgba(34,197,94,0.15);
          border: 2px solid var(--green);
          box-shadow: 0 0 12px rgba(34,197,94,0.3);
        }

        .stage-icon { font-size: 20px; line-height: 1; }
        .stage-node.done .stage-icon { color: var(--green); font-size: 18px; font-weight: bold; }

        .pulse-ring {
          position: absolute; inset: -6px; border-radius: 50%;
          border: 2px solid var(--accent);
          animation: pulse 1.5s ease-out infinite;
        }
        @keyframes pulse {
          0% { transform: scale(1); opacity: 0.8; }
          100% { transform: scale(1.5); opacity: 0; }
        }

        .stage-info { text-align: center; }
        .stage-label { font-size: 12px; font-weight: 700; color: var(--text); margin-bottom: 2px; }
        .stage-desc { font-size: 10px; color: var(--text3); font-family: var(--mono); }

        .stage-connector {
          position: absolute;
          top: 26px; left: calc(50% + 30px);
          width: calc(100% - 60px); height: 2px;
          background: var(--border);
          transition: background 0.5s;
          z-index: 0;
        }
        .stage-connector.done { background: var(--green); }

        @media (max-width: 640px) {
          .pipeline-stages { flex-direction: column; gap: 12px; align-items: flex-start; }
          .stage-item { flex-direction: row; gap: 12px; }
          .stage-connector { display: none; }
        }
      `}</style>
    </div>
  );
}
