import { useEffect, useRef, useState } from "react";
import type { Conversation, Health, Timing, Scenario } from "./types";
import { unresolvedTurn } from "./chat";
import { activeConditions, policyStatus } from "./configuration";
import { Notice } from "./fields";
interface Props {
  scenario: Scenario;
  hiddenInSnapshot?: string[];
  draftChanged: boolean;
  active: Conversation | undefined;
  conversations: Conversation[];
  waiting: boolean;
  health: Health | null;
  newBusy: boolean;
  onNew: () => void;
  onSwitch: (id: string | null) => void;
  onSend: (message: string) => void;
  onRetry: () => void;
  onCancel: () => void;
  onRefresh: () => void;
  onObserve?: () => void;
}
const seconds = (ms: number) => (ms / 1000).toFixed(2) + " s";
export function ChatPanel({
  scenario,
  hiddenInSnapshot = [],
  draftChanged,
  active,
  conversations,
  waiting,
  health,
  newBusy,
  onNew,
  onSwitch,
  onSend,
  onRetry,
  onCancel,
  onRefresh,
  onObserve,
}: Props) {
  const [message, setMessage] = useState("");
  const bottom = useRef<HTMLDivElement>(null);
  const form = useRef<HTMLFormElement>(null);
  useEffect(() => {
    setMessage("");
  }, [active?.id]);
  useEffect(() => {
    bottom.current?.scrollIntoView?.({ block: "end", behavior: "smooth" });
  }, [active?.messages.length, active?.id, waiting]);
  const unresolved = unresolvedTurn(active);
  const configured = health?.configured === true;
  const sendable = Boolean(
    active && configured && !waiting && !unresolved && !newBusy,
  );
  const enabled = active ? activeConditions(active.configuration) : [];
  return (
    <section className="panel chat-panel" aria-labelledby="chat-heading">
      <div className="panel-title">
        <div>
          <span className="panel-index">
            {active ? "ACTIVE CONVERSATION" : "CHAT"}
          </span>
          <h2 id="chat-heading">Conversation</h2>
        </div>
        <div className="chat-title-actions">
          {active && onObserve && (
            <button className="button secondary small" onClick={onObserve}>
              Record observation
            </button>
          )}
          <button
            className="button primary small"
            onClick={onNew}
            disabled={newBusy}
          >
            {newBusy ? "Creating snapshot…" : "New conversation"}
          </button>
        </div>
      </div>
      <div className="chat-top">
        <label className="conversation-picker">
          <span className="sr-only">Conversation history</span>
          <select
            value={active?.id ?? ""}
            onChange={(e) => onSwitch(e.target.value || null)}
          >
            <option value="">Select a conversation</option>
            {[...conversations].reverse().map((c) => (
              <option key={c.id} value={c.id}>
                {c.title} · {new Date(c.createdAt).toLocaleString()}
              </option>
            ))}
          </select>
        </label>
        {!active && (
          <div className="active-context">
            <h3>{scenario.name}</h3>
            <p className="task-brief">{scenario.customerBrief}</p>
          </div>
        )}
        {active && (
          <div className="active-context">
            <div className="active-context-title">
              <strong>
                {active.configuration.scenario.name.replace(
                  "Fictional fixture: ",
                  "",
                )}
              </strong>
              <span
                className={"draft-status " + (draftChanged ? "changed" : "")}
              >
                {draftChanged
                  ? "Draft changes pending"
                  : "Draft matches session"}
              </span>
            </div>
            <p className="task-brief">
              {active.configuration.scenario.customerBrief}
            </p>
            <details className="session-details">
              <summary>Session details</summary>
              <div className="snapshot-summary">
                <span className="snapshot-title">Active snapshot</span>
                <div className="condition-chips">
                  {enabled.length ? (
                    enabled.map((m) => (
                      <span key={m.id}>
                        {m.name}:{" "}
                        <b>
                          {m.options.find((o) => o.key === m.selectedOption)
                            ?.label ?? m.selectedOption}
                        </b>
                      </span>
                    ))
                  ) : (
                    <span>All behavioral modules disabled</span>
                  )}
                </div>
                {enabled.length > 0 && (
                  <dl
                    className="condition-instructions"
                    aria-label="Selected condition instructions"
                  >
                    {enabled.map((m) => {
                      const option = m.options.find(
                        (o) => o.key === m.selectedOption,
                      );
                      return (
                        <div key={m.id}>
                          <dt>
                            {m.name}: {option?.label ?? m.selectedOption} ·
                            instruction in this snapshot
                          </dt>
                          <dd>
                            {m.kind === "runtime"
                              ? "Runtime setting, not sent to the model: each reply is revealed after " +
                                (
                                  (option?.runtime?.targetDelayMs ?? 0) / 1000
                                ).toFixed(1) +
                                " s or when it arrives, whichever is later."
                              : option?.promptText}
                          </dd>
                        </div>
                      );
                    })}
                  </dl>
                )}
                <p className="snapshot-model">
                  CSR policy: {policyStatus(active.configuration).detail}
                </p>
                {hiddenInSnapshot.length > 0 && (
                  <div
                    className="snapshot-hidden"
                    aria-label="Snapshot settings not shown on the configuration screen"
                  >
                    <p className="snapshot-model">
                      This snapshot differs from the standard configuration in
                      settings the configuration screen does not show:
                    </p>
                    <ul>
                      {hiddenInSnapshot.map((item) => (
                        <li key={item}>{item}</li>
                      ))}
                    </ul>
                  </div>
                )}
                <p className="snapshot-model">
                  Requested model:{" "}
                  <code>
                    {active.requestedModel ?? "Not configured at creation"}
                  </code>
                </p>
                <p className="help">
                  Revision {active.configuration.revision}. Changes to the draft
                  apply to a new conversation.
                </p>
              </div>
            </details>
          </div>
        )}
      </div>
      <div
        className="chat-messages"
        role="log"
        aria-label="Conversation messages"
        aria-live="polite"
        aria-relevant="additions text"
      >
        {!active || active.messages.length === 0 ? (
          <div className="chat-empty">
            <span className="empty-mark" aria-hidden="true">
              ↔
            </span>
            <h3>
              {active ? "Ready for a customer message" : "Start a conversation"}
            </h3>
            <p>
              {active
                ? "Write as the customer using the task above."
                : configured
                  ? "Start a new conversation."
                  : "Review your modules, then check configuration."}
            </p>
          </div>
        ) : (
          active.messages.map((item) => (
            <article className={"chat-message " + item.role} key={item.id}>
              <div className="message-author">
                <span className="avatar" aria-hidden="true">
                  {item.role === "user" ? "U" : "C"}
                </span>
                <span>
                  {item.role === "user"
                    ? "Customer"
                    : "AI customer service representative"}
                </span>
                {item.status === "failed" && (
                  <span className="message-state failed">Failed</span>
                )}
                {item.status === "cancelled" && (
                  <span className="message-state">Cancelled</span>
                )}
              </div>
              <div className="message-content">{item.content}</div>
              {item.error && (
                <div className="message-error" role="alert">
                  {item.error}
                </div>
              )}
              {item.role === "assistant"}
            </article>
          ))
        )}
        {waiting && (
          <div className="waiting" role="status">
            <span className="waiting-dots" aria-hidden="true">
              <i />
              <i />
              <i />
            </span>
            <span>Waiting for a complete reply…</span>
            <button className="text-button" onClick={onCancel}>
              Cancel
            </button>
          </div>
        )}
        <div ref={bottom} />
      </div>
      <div className="composer-area">
        {!configured && (
          <Notice kind="warning">
            Model not configured.{" "}
            <button className="text-button" onClick={onRefresh}>
              Check configuration
            </button>
          </Notice>
        )}
        {active &&
          active.requestedModel !== health?.requestedModel &&
          configured && (
            <Notice kind="warning">
              The configured model differs from this snapshot. Start a new
              conversation to use the current model.
            </Notice>
          )}
        {unresolved && !waiting && (
          <div className="retry-bar">
            <span>
              This turn is unresolved. Retry it or start a new conversation.
            </span>
            <button
              className="button secondary small"
              disabled={!configured || newBusy}
              onClick={onRetry}
            >
              Retry turn
            </button>
          </div>
        )}
        <form
          ref={form}
          onSubmit={(e) => {
            e.preventDefault();
            if (sendable && message.trim()) {
              onSend(message);
              setMessage("");
            }
          }}
        >
          <label className="sr-only" htmlFor="customer-message">
            Customer message
          </label>
          <textarea
            id="customer-message"
            placeholder={
              active
                ? "Write a customer message…"
                : "Start a new conversation to write a message…"
            }
            value={message}
            onChange={(e) => setMessage(e.target.value)}
            disabled={!sendable}
            rows={3}
            onKeyDown={(e) => {
              if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
                e.preventDefault();
                form.current?.requestSubmit();
              }
            }}
          />
          <div className="composer-footer">
            <span>
              {waiting
                ? "One request at a time"
                : active
                  ? "Ctrl / ⌘ + Enter to send"
                  : "No active conversation"}
            </span>
            <button
              className="button primary"
              disabled={!sendable || !message.trim()}
              type="submit"
              aria-label="Send message"
            >
              Send <span aria-hidden="true">↑</span>
            </button>
          </div>
        </form>
      </div>
    </section>
  );
}
