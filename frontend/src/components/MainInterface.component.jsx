import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { SplitDivider, useStackWidth } from "../SplitDivider";
import Chat from "./Chat.component";
import ReasoningTerminal from "./ReasoningTerminal.component";
import ScenarioText from "./ScenarioText.component";
import "./MainInterface.style.css";

const findOption = (module, key) =>
  module.options.find((option) => option.key === key);

// An instruction can start with a line that says when the backend sends it ("Send: always"). That line is a
// timing rule and not part of what the CSR is told, so it is not shown.
export const instructionText = (promptText) =>
  (promptText ?? "").replace(/^[ \t]*Send:[^\n]*(\r?\n|$)/, "");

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
          <ScenarioText
            text={scenario?.customerBrief ?? "No scenario selected."}
          />
        </section>

        {scenario?.privateCustomerBackground?.trim() && (
          <section className="main-interface-subsection">
            <h2>Your situation</h2>
            <ScenarioText text={scenario.privateCustomerBackground} />
          </section>
        )}

        {scenario?.customerBooking?.trim() && (
          <section className="main-interface-subsection">
            <h2>Your booking</h2>
            <ScenarioText text={scenario.customerBooking} />
          </section>
        )}

        <section className="main-interface-subsection">
          <h2>Your goals</h2>
          <ul className="main-interface-goals">
            <li>Explain the problem in your own words.</li>
            <li>Find out what happened and why.</li>
            <li>Ask about options until you understand them.</li>
            <li>Accept a fix that works for you or refuse ones that don’t.</li>
            <li>End when the case is resolved or nothing more can be done.</li>
          </ul>
        </section>

        <section className="main-interface-subsection">
          <h2>Failure mode</h2>
          {!failureMode?.failure && <p>No failure mode selected.</p>}

          {failureOption && (
            <div className="main-interface-failure">
              <h3>{failureOption.label}</h3>
              <p>{instructionText(failureOption.promptText)}</p>
            </div>
          )}

          {recoveryOption && (
            <div className="main-interface-failure">
              <h3>
                {failureModules.recovery.name}: {recoveryOption.label}
              </h3>
              <p>{instructionText(recoveryOption.promptText)}</p>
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
          <ReasoningTerminal
            lines={reasoningLines}
            waiting={reasoningWaiting}
          />
        </div>
      </div>
    </section>
  );
}
