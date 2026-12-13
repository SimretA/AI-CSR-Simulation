import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { SplitDivider, useStackWidth } from "../SplitDivider";
import Chat from "./Chat.component";
import ReasoningTerminal from "./ReasoningTerminal.component";
import "./MainInterface.style.css";

const findOption = (module, key) =>
  module.options.find((option) => option.key === key);

export default function MainInterface({
  scenario,
  failureMode,
  policyText,
  participantId,
  moduleSelections,
}) {
  const container = useRef(null);
  const [leftWidth, setLeftWidth] = useStackWidth();
  const [failureModules, setFailureModules] = useState(null);
  const [reasoningLines, setReasoningLines] = useState([]);
  const [reasoningWaiting, setReasoningWaiting] = useState(false);

  function appendReasoning(line) {
    setReasoningLines((current) => [
      ...current,
      { at: Date.now(), kind: "info", ...line },
    ]);
  }

  useEffect(() => {
    api
      .defaults()
      .then(({ configuration }) =>
        setFailureModules({
          failure: configuration.failure,
          recovery: configuration.failureRecovery,
        }),
      )
      .catch(() => {});
  }, []);

  const failureOption =
    failureModules && failureMode?.failure
      ? findOption(failureModules.failure, failureMode.failure)
      : null;
  const recoveryOption =
    failureModules &&
    failureModules.recovery.appliesTo.includes(failureMode?.failure)
      ? findOption(
          failureModules.recovery,
          failureMode.afterFailure ?? failureModules.recovery.selectedOption,
        )
      : null;

  useEffect(() => {
    console.log("DEBUG failureMode ", failureMode);
  }, [failureMode]);

  return (
    <section
      className="main-interface"
      ref={container}
      style={{ "--left-width": `${leftWidth}px` }}
    >
      <div className="main-interface-pane main-interface-left">
        {participantId && (
          <p className="main-interface-participant-id">
            Participant ID: {participantId}
          </p>
        )}
        <section className="main-interface-subsection">
          <h2>Scenario{scenario ? `: ${scenario.name}` : ""}</h2>
          <p style={{ whiteSpace: "pre-wrap" }}>
            {scenario?.customerBrief ?? "No scenario selected."}
          </p>
        </section>

        {scenario?.customerBooking?.trim() && (
          <section className="main-interface-subsection">
            <h2>Your booking</h2>
            <p style={{ whiteSpace: "pre-wrap" }}>{scenario.customerBooking}</p>
          </section>
        )}

        {scenario?.privateCustomerBackground?.trim() && (
          <section className="main-interface-subsection">
            <h2>Your situation</h2>
            <p style={{ whiteSpace: "pre-wrap" }}>
              {scenario.privateCustomerBackground}
            </p>
          </section>
        )}

        <section className="main-interface-subsection">
          <h2>Your goals</h2>
          <ul className="main-interface-goals">
            <li>
              Explain your problem to the customer service representative in
              your own words.
            </li>
            <li>Find out what actually happened with your case and why.</li>
            <li>
              Ask about the options available to you, and ask follow-up
              questions until you understand them.
            </li>
            <li>
              Agree to a solution that works for you, or decline the ones that
              don't.
            </li>
            <li>
              End the conversation once your case is resolved or you feel
              nothing more can be done.
            </li>
          </ul>
        </section>

        <section className="main-interface-subsection">
          <h2>Failure mode</h2>
          {!failureMode?.failure && <p>No failure mode selected.</p>}

          {failureOption && (
            <div className="main-interface-failure">
              <h3>{failureOption.label}</h3>
              <p>{failureOption.promptText}</p>
            </div>
          )}

          {recoveryOption && (
            <div className="main-interface-failure">
              <h3>
                {failureModules.recovery.name}: {recoveryOption.label}
              </h3>
              <p>{recoveryOption.promptText}</p>
            </div>
          )}
        </section>
      </div>

      <SplitDivider
        width={leftWidth}
        onChange={setLeftWidth}
        container={container}
      />

      <div className="main-interface-pane main-interface-right">
        <div className="main-interface-chat">
          <Chat
            scenario={scenario}
            failureMode={failureMode}
            policyText={policyText}
            moduleSelections={moduleSelections}
            onReasoning={appendReasoning}
            onReasoningReset={() => setReasoningLines([])}
            onReasoningWaiting={setReasoningWaiting}
          />
        </div>
        <div className="main-interface-reasoning">
          <ReasoningTerminal lines={reasoningLines} waiting={reasoningWaiting} />
        </div>
      </div>
    </section>
  );
}
