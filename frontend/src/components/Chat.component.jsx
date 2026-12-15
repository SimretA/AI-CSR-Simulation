import { useEffect, useRef, useState } from "react";
import { api, errorText } from "../api";
import "./Chat.style.css";

// Switches the scripted failure on for the selected option (off for None). Recovery follows any
// failure listed in failureRecovery.appliesTo (all failures in the current defaults).
function withFailureMode(configuration, { failure, afterFailure }) {
  const failureModule = configuration.failure;
  const recoveryModule = configuration.failureRecovery;
  if (!failureModule || !recoveryModule) return configuration;
  const recoveryOn =
    failure !== null && recoveryModule.appliesTo.includes(failure);
  return {
    ...configuration,
    failure: {
      ...failureModule,
      enabled: failure !== null,
      selectedOption: failure ?? failureModule.selectedOption,
    },
    failureRecovery: {
      ...recoveryModule,
      enabled: recoveryOn,
      selectedOption: afterFailure ?? recoveryModule.selectedOption,
    },
  };
}

// moduleSelections maps module id → option key, or null/undefined when that module stays off.
function withModules(configuration, moduleSelections) {
  if (!moduleSelections || Object.keys(moduleSelections).length === 0) {
    return configuration;
  }
  return {
    ...configuration,
    modules: configuration.modules.map((module) => {
      if (!(module.id in moduleSelections)) return module;
      const selected = moduleSelections[module.id];
      return {
        ...module,
        enabled: selected !== null,
        selectedOption: selected ?? module.selectedOption,
      };
    }),
  };
}

const NO_FAILURE = { failure: null, afterFailure: null };

// policyText null means the policy has not been loaded or edited, so the default one is used.
function summarizeConfiguration(configuration, compilation) {
  const layers = (compilation.sections ?? []).map((section) => section.label);
  const enabledModules = (configuration.modules ?? [])
    .filter((module) => module.enabled)
    .map((module) => {
      const option = module.options.find((o) => o.key === module.selectedOption);
      return `${module.name}${option ? `=${option.label}` : ""}`;
    });
  const failure =
    configuration.failure?.enabled &&
    configuration.failure.options.find(
      (option) => option.key === configuration.failure.selectedOption,
    );
  return { layers, enabledModules, failure };
}

export default function Chat({
  scenario,
  failureMode = NO_FAILURE,
  policyText = null,
  moduleSelections = {},
  onReasoning,
  onReasoningReset,
  onReasoningWaiting,
}) {
  const [session, setSession] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [waiting, setWaiting] = useState(false);
  const [error, setError] = useState(null);
  const bottomRef = useRef(null);

  function trace(line) {
    onReasoning?.(line);
  }

  // The backend only answers when the request carries the fingerprint of the compiled configuration and the
  // model it is configured with, so both are fetched once per scenario before the first message.
  useEffect(() => {
    if (!scenario) return;
    const controller = new AbortController();
    setSession(null);
    setMessages([]);
    setError(null);
    onReasoningReset?.();
    onReasoningWaiting?.(false);

    async function startSession() {
      trace({ tag: "session", kind: "step", text: "loading defaults and model…" });
      const [defaults, health] = await Promise.all([
        api.defaults(controller.signal),
        api.health(controller.signal),
      ]);
      const configuration = withModules(
        withFailureMode(
          {
            ...defaults.configuration,
            scenario,
            policyText: policyText ?? defaults.configuration.policyText,
          },
          failureMode,
        ),
        moduleSelections,
      );
      trace({ tag: "session", kind: "step", text: "compiling CSR prompt…" });
      const compilation = await api.compile(configuration, controller.signal);
      const summary = summarizeConfiguration(configuration, compilation);
      trace({
        tag: "session",
        text: `fingerprint ${compilation.fingerprint.slice(0, 12)}…`,
      });
      trace({
        tag: "session",
        text: `layers: ${summary.layers.join(" → ") || "(none)"}`,
      });
      if (summary.enabledModules.length) {
        trace({
          tag: "session",
          text: `modules: ${summary.enabledModules.join(", ")}`,
        });
      } else {
        trace({ tag: "session", text: "modules: none enabled" });
      }
      if (summary.failure) {
        trace({
          tag: "session",
          kind: "warn",
          text: `failure armed: ${summary.failure.label}`,
        });
      } else {
        trace({ tag: "session", text: "failure: none" });
      }
      setSession({
        id: crypto.randomUUID(),
        configuration,
        fingerprint: compilation.fingerprint,
        model: health.requestedModel,
      });
      trace({
        tag: "session",
        kind: "step",
        text: `ready · model ${health.requestedModel ?? "default"}`,
      });
    }

    startSession().catch((err) => {
      if (!controller.signal.aborted) {
        setError(errorText(err));
        trace({ tag: "session", kind: "error", text: errorText(err) });
      }
    });
    return () => controller.abort();
  }, [scenario, failureMode, policyText, moduleSelections]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, waiting]);

  async function sendMessage(event) {
    event.preventDefault();
    const text = input.trim();
    if (!text || waiting || !session) return;

    const history = messages;
    setMessages([...history, { role: "user", content: text }]);
    setInput("");
    setError(null);
    setWaiting(true);
    onReasoningWaiting?.(true);
    const preview = text.length > 72 ? `${text.slice(0, 72)}…` : text;
    trace({ tag: "turn", kind: "step", text: `customer → ${preview}` });
    trace({
      tag: "turn",
      text: `invoke model ${session.model ?? "default"} with compiled fingerprint`,
    });

    try {
      const reply = await api.chat({
        configuration: session.configuration,
        history,
        message: text,
        sessionId: session.id,
        requestId: crypto.randomUUID(),
        requestedModel: session.model,
        fingerprint: session.fingerprint,
      });
      setMessages([...history, { role: "user", content: text }, { role: "assistant", content: reply.text }]);
      const latency =
        typeof reply.modelLatencyMs === "number"
          ? `${Math.round(reply.modelLatencyMs)}ms`
          : "n/a";
      trace({
        tag: "turn",
        kind: "step",
        text: `CSR reply received · ${latency} · ${reply.actualModel ?? session.model ?? "model"}`,
      });
      // What the backend put into the request behind this reply: the record sections returned for what the
      // customer has written so far, and the outcomes of actions the customer has accepted.
      if (Array.isArray(reply.lookups)) {
        trace({
          tag: "lookup",
          text: reply.lookups.length
            ? `records returned: ${reply.lookups.join(", ")}`
            : "no record returned yet · the customer has not written what the lookup needs",
        });
      }
      if (reply.actions?.length) {
        trace({
          tag: "lookup",
          kind: "step",
          text: `accepted by the customer and recorded: ${reply.actions.join(", ")}`,
        });
      }
      const reasoning = reply.failureReasoning;
      if (reasoning?.invoked && reasoning.excerpt) {
        trace({
          tag: "failure",
          kind: "warn",
          text: `invoked · excerpt: ${reasoning.excerpt}`,
        });
      } else if (reasoning && !reasoning.invoked) {
        // Also reported while a failure about the recorded case is not sent yet: it waits for the first lookup.
        trace({
          tag: "failure",
          text: "not invoked this turn",
        });
      } else if (session.configuration.failure?.enabled) {
        // The customer reply can still contain the scripted failure; this only means the hidden
        // invoked/excerpt block was missing or unparseable.
        trace({
          tag: "failure",
          kind: "warn",
          text: "reply may include the failure, but the model omitted the reasoning trailer (invoked/excerpt)",
        });
      }
    } catch (err) {
      // Put the unanswered message back in the box so it can be sent again.
      setMessages(history);
      setInput(text);
      const message = errorText(err);
      console.error("[chat] model request failed:", message, err);
      setError(message);
      trace({ tag: "turn", kind: "error", text: message });
    } finally {
      setWaiting(false);
      onReasoningWaiting?.(false);
    }
  }

  if (!scenario) {
    return <p className="chat-placeholder">Choose a scenario on the setup page to start chatting.</p>;
  }

  return (
    <div className="chat">
      <div className="chat-list">
        {messages.length === 0 && !waiting && (
          <p className="chat-placeholder">Send a message to start the conversation.</p>
        )}
        {messages.map((message, index) => (
          <div key={index} className={`chat-bubble chat-bubble-${message.role}`}>
            {message.content}
          </div>
        ))}
        {waiting && <div className="chat-bubble chat-bubble-assistant">Typing…</div>}
        <div ref={bottomRef} />
      </div>

      {error && (
        <p className="chat-error" role="alert">
          {error}
        </p>
      )}

      <form className="chat-input" onSubmit={sendMessage}>
        <textarea
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) sendMessage(e);
          }}
          placeholder={session ? "Type your message…" : "Connecting…"}
          rows={2}
          disabled={!session}
        />
        <button type="submit" disabled={!session || waiting || !input.trim()}>
          Send
        </button>
      </form>
    </div>
  );
}
