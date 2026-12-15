import React from "react";
import CSRPolicy from "./CSRPolicy.component";
import Scenario from "./Scenario.component";
import CSRFailures from "./CSRFailures.component";
import BehavioralModules from "./BehavioralModules.component";
import { useNavigate } from "react-router";
import "./SetupCSR.style.css";

export default function SetupCSR({
  selectedScenario,
  setSelectedScenario,
  failureMode,
  setFailureMode,
  policyText,
  setPolicyText,
  moduleSelections,
  setModuleSelections,
}) {
  const navigate = useNavigate();

  return (
    <div className="setup-csr">
      {/* CSR Policy */}
      <CSRPolicy policyText={policyText} setPolicyText={setPolicyText} />

      {/* Scenario */}
      <Scenario
        selectedScenario={selectedScenario}
        setSelectedScenario={setSelectedScenario}
      />

      {/* Behavioral modules */}
      <BehavioralModules
        moduleSelections={moduleSelections}
        setModuleSelections={setModuleSelections}
      />

      {/* Failure mode */}
      <CSRFailures failureMode={failureMode} setFailureMode={setFailureMode} />

      {/* button to go to chat */}
      <button className="go-to-chat-button" onClick={() => navigate("/chat")}>
        Go to Chat
      </button>
    </div>
  );
}
