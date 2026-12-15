import { useMemo, useState } from "react";
import ScenarioText from "./ScenarioText.component";
import "./RoleplaySetup.style.css";

const GOALS = [
  "Explain the problem in your own words.",
  "Find out what happened and why.",
  "Ask about options until you understand them.",
  "Accept a fix that works for you or refuse ones that don’t.",
  "End when the case is resolved or nothing more can be done.",
];

function buildSteps(scenario) {
  const steps = [
    {
      id: "scenario",
      label: "Scenario",
      title: scenario ? `Scenario: ${scenario.name}` : "Scenario",
      body: scenario?.customerBrief ?? "No scenario selected.",
    },
  ];

  if (scenario?.privateCustomerBackground?.trim()) {
    steps.push({
      id: "situation",
      label: "Situation",
      title: "Your situation",
      body: scenario.privateCustomerBackground,
    });
  }

  if (scenario?.customerBooking?.trim()) {
    steps.push({
      id: "booking",
      label: "Booking",
      title: "Your booking",
      body: scenario.customerBooking,
    });
  }

  steps.push({
    id: "goals",
    label: "Goals",
    title: "Your goals",
    goals: GOALS,
  });

  return steps;
}

export default function RoleplaySetup({ scenario, participantId, onContinue }) {
  const steps = useMemo(() => buildSteps(scenario), [scenario]);
  const [index, setIndex] = useState(0);
  const step = steps[index];
  const isFirst = index === 0;
  const isLast = index === steps.length - 1;

  return (
    <section className="roleplay-setup">
      {participantId && (
        <p className="roleplay-setup-participant-id">
          Participant ID: {participantId}
        </p>
      )}

      <ol
        className="roleplay-setup-progress"
        aria-label="Roleplay setup progress"
      >
        {steps.map((item, stepIndex) => {
          const state =
            stepIndex < index
              ? "done"
              : stepIndex === index
                ? "current"
                : "upcoming";
          return (
            <li
              key={item.id}
              className={`roleplay-setup-progress-item roleplay-setup-progress-item-${state}`}
            >
              <span
                className="roleplay-setup-progress-number"
                aria-hidden="true"
              >
                {stepIndex + 1}
              </span>
              <span className="roleplay-setup-progress-label">
                {item.label}
              </span>
            </li>
          );
        })}
      </ol>

      <p className="roleplay-setup-step-count">
        Step {index + 1} of {steps.length}
      </p>

      <section className="roleplay-setup-panel" aria-live="polite">
        <h2>{step.title}</h2>
        {step.goals ? (
          <ul className="roleplay-setup-goals">
            {step.goals.map((goal) => (
              <li key={goal}>{goal}</li>
            ))}
          </ul>
        ) : (
          <ScenarioText text={step.body} />
        )}
      </section>

      <div className="roleplay-setup-actions">
        <button
          type="button"
          className="roleplay-setup-button secondary"
          onClick={() => setIndex((current) => Math.max(0, current - 1))}
          disabled={isFirst}
        >
          Back
        </button>
        {isLast ? (
          <button
            type="button"
            className="roleplay-setup-button primary"
            onClick={onContinue}
          >
            Start chat
          </button>
        ) : (
          <button
            type="button"
            className="roleplay-setup-button primary"
            onClick={() =>
              setIndex((current) => Math.min(steps.length - 1, current + 1))
            }
          >
            Next
          </button>
        )}
      </div>
    </section>
  );
}
