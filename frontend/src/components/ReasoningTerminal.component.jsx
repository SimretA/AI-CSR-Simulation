import { useEffect, useRef } from "react";
import "./ReasoningTerminal.style.css";

function formatTime(timestamp) {
  return new Date(timestamp).toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

export default function ReasoningTerminal({ lines = [], waiting = false }) {
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [lines, waiting]);

  return (
    <div className="reasoning-terminal" role="log" aria-label="AI CSR reasoning steps">
      <div className="reasoning-terminal-header">
        <span className="reasoning-terminal-dot" />
        <span className="reasoning-terminal-title">csr · reasoning</span>
      </div>
      <pre className="reasoning-terminal-body">
        {lines.length === 0 && !waiting && (
          <span className="reasoning-terminal-muted">
            waiting for session…
          </span>
        )}
        {lines.map((line, index) => (
          <div
            key={`${line.at}-${index}`}
            className={`reasoning-terminal-line reasoning-terminal-${line.kind ?? "info"}${
              line.tag === "failure" ? " reasoning-terminal-failure" : ""
            }`}
          >
            <span className="reasoning-terminal-time">{formatTime(line.at)}</span>
            <span className="reasoning-terminal-tag">[{line.tag}]</span>
            <span className="reasoning-terminal-text">{line.text}</span>
          </div>
        ))}
        {waiting && (
          <div className="reasoning-terminal-line reasoning-terminal-step">
            <span className="reasoning-terminal-time">{formatTime(Date.now())}</span>
            <span className="reasoning-terminal-tag">[turn]</span>
            <span className="reasoning-terminal-text">
              generating reply
              <span className="reasoning-terminal-cursor" aria-hidden="true" />
            </span>
          </div>
        )}
        <div ref={bottomRef} />
      </pre>
    </div>
  );
}
