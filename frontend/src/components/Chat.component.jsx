import { useEffect, useRef, useState } from "react";
import { api, errorText } from "../api";
import "./Chat.style.css";

// Switches the scripted failure on for the selected option (off for None). What happens after the failure
// is only switched on for the failures it is defined for.
function withFailureMode(configuration, { failure, afterFailure }) {
  const failureModule = configuration.failure;
  const recoveryModule = configuration.failureRecovery;
  if (!failureModule || !recoveryModule) return configuration;
  return {
    ...configuration,
    failure: {
      ...failureModule,
      enabled: failure !== null,
      selectedOption: failure ?? failureModule.selectedOption,
    },
    failureRecovery: {
      ...recoveryModule,
      enabled: recoveryModule.appliesTo.includes(failure),
      selectedOption: afterFailure ?? recoveryModule.selectedOption,
    },
  };
}

const NO_FAILURE = { failure: null, afterFailure: null };

// policyText null means the policy has not been loaded or edited, so the default one is used.
export default function Chat({
  scenario,
  failureMode = NO_FAILURE,
  policyText = null,
}) {
  const [session, setSession] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [waiting, setWaiting] = useState(false);
  const [error, setError] = useState(null);
  const bottomRef = useRef(null);

  // The backend only answers when the request carries the fingerprint of the compiled configuration and the
  // model it is configured with, so both are fetched once per scenario before the first message.
  useEffect(() => {
    if (!scenario) return;
    const controller = new AbortController();
    setSession(null);
    setMessages([]);
    setError(null);

    async function startSession() {
      const [defaults, health] = await Promise.all([
        api.defaults(controller.signal),
        api.health(controller.signal),
      ]);
      const configuration = withFailureMode(
        {
          ...defaults.configuration,
          scenario,
          policyText: policyText ?? defaults.configuration.policyText,
        },
        failureMode,
      );
      const compilation = await api.compile(configuration, controller.signal);
      setSession({
        id: crypto.randomUUID(),
        configuration,
        fingerprint: compilation.fingerprint,
        model: health.requestedModel,
      });
    }

    startSession().catch((err) => {
      if (!controller.signal.aborted) setError(errorText(err));
    });
    return () => controller.abort();
  }, [scenario, failureMode, policyText]);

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
    } catch (err) {
      // Put the unanswered message back in the box so it can be sent again.
      setMessages(history);
      setInput(text);
      setError(errorText(err));
    } finally {
      setWaiting(false);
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
