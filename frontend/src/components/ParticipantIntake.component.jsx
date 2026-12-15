import { useEffect, useState } from "react";
import { api, errorText } from "../api";
import "./ParticipantIntake.style.css";

export default function ParticipantIntake({ onStart }) {
  const [modules, setModules] = useState(null);
  const [error, setError] = useState(null);
  const [participantId, setParticipantId] = useState("");
  const [failureKey, setFailureKey] = useState(null);
  const [afterFailureKey, setAfterFailureKey] = useState(null);

  useEffect(() => {
    const controller = new AbortController();
    api
      .defaults(controller.signal)
      .then(({ configuration }) => {
        const recovery = configuration.failureRecovery;
        setModules({
          failure: configuration.failure,
          recovery,
        });
        setAfterFailureKey(recovery.selectedOption);
      })
      .catch((err) => {
        if (!controller.signal.aborted) setError(errorText(err));
      });
    return () => controller.abort();
  }, []);

  function start() {
    const id = participantId.trim();
    if (!id) return;
    onStart({
      participantId: id,
      failureMode: {
        failure: failureKey,
        afterFailure: afterFailureKey,
      },
    });
  }

  if (error) return <p role="alert">{error}</p>;
  if (!modules) return <p>Loading…</p>;

  const { failure, recovery } = modules;
  const recoveryApplies =
    failureKey !== null && recovery.appliesTo.includes(failureKey);

  return (
    <section className="participant-intake">
      <h2>Welcome</h2>
      <p className="participant-intake-intro">
        Choose a failure mode and what should happen after it, enter your
        participant ID, then start the chat.
      </p>

      <label className="participant-intake-id">
        <span>Participant ID</span>
        <input
          type="text"
          value={participantId}
          onChange={(e) => setParticipantId(e.target.value)}
          autoComplete="off"
          placeholder="e.g. P-042"
        />
      </label>

      <br />
      <br />

      <fieldset className="participant-intake-failures">
        <legend>Failure mode</legend>
        <ul className="participant-intake-failure-list">
          <li>
            <button
              type="button"
              className={
                failureKey === null
                  ? "participant-intake-choice active"
                  : "participant-intake-choice"
              }
              onClick={() => setFailureKey(null)}
            >
              None
            </button>
          </li>
          {failure.options.map((option) => (
            <li key={option.key}>
              <button
                type="button"
                className={
                  failureKey === option.key
                    ? "participant-intake-choice active"
                    : "participant-intake-choice"
                }
                onClick={() => setFailureKey(option.key)}
              >
                {option.label}
              </button>
            </li>
          ))}
        </ul>
      </fieldset>

      <br />
      <br />

      {recoveryApplies && (
        <fieldset className="participant-intake-failures">
          <legend>{recovery.name}</legend>
          <ul className="participant-intake-failure-list">
            {recovery.options.map((option) => (
              <li key={option.key}>
                <button
                  type="button"
                  className={
                    afterFailureKey === option.key
                      ? "participant-intake-choice active"
                      : "participant-intake-choice"
                  }
                  onClick={() => setAfterFailureKey(option.key)}
                >
                  {option.label}
                </button>
              </li>
            ))}
          </ul>
        </fieldset>
      )}

      <button
        type="button"
        className="participant-intake-start"
        onClick={start}
        disabled={!participantId.trim()}
      >
        Start
      </button>
    </section>
  );
}
