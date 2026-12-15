import { useEffect, useState } from "react";

import { Route, Routes, useNavigate } from "react-router";
import { getScenarios } from "./api";
import type { Scenario } from "./types";

import "./App.style.css";
import ParticipantIntake from "./components/ParticipantIntake.component";
import RoleplaySetup from "./components/RoleplaySetup.component";
import MainInterface from "./components/MainInterface.component";
import SetupCSR from "./components/SetupCSR.component";

export default function App() {
  const navigate = useNavigate();
  const [selectedScenario, setSelectedScenario] = useState<Scenario | null>(
    null,
  );
  const [failureMode, setFailureMode] = useState<{
    failure: string | null;
    afterFailure: string | null;
  }>({ failure: "repeated_or_looped", afterFailure: null });
  const [policyText, setPolicyText] = useState<string | null>(null);
  const [participantId, setParticipantId] = useState("");
  // module id → selected option key, or null when that module is off
  const [moduleSelections, setModuleSelections] = useState<
    Record<string, string | null>
  >({});

  useEffect(() => {
    getScenarios()
      .then((list) =>
        setSelectedScenario((current) => current ?? list[0] ?? null),
      )
      .catch(() => {});
  }, []);

  return (
    <div>
      <header className="header">
        <h1>AI-CSR Playground</h1>

        {/* right side menu */}
        <div className="header-menu">
          <button
            className="header-menu-button"
            onClick={() => navigate("/setup")}
          >
            Edit AI CSR
          </button>
          {/* <button
            className="header-menu-button"
            onClick={() => navigate("/scenario")}
          >
            Scenario
          </button> */}
        </div>
      </header>

      {/* main content */}
      <main className="main-content">
        <Routes>
          <Route
            path="/"
            element={
              <ParticipantIntake
                onStart={(payload: {
                  participantId: string;
                  failureMode: {
                    failure: string | null;
                    afterFailure: string | null;
                  };
                }) => {
                  const { participantId: id, failureMode: mode } = payload;
                  setParticipantId(id);
                  setFailureMode(mode);
                  navigate("/roleplay");
                }}
              />
            }
          />
          <Route
            path="/roleplay"
            element={
              <RoleplaySetup
                scenario={selectedScenario}
                participantId={participantId}
                onContinue={() => navigate("/chat")}
              />
            }
          />
          <Route
            path="/setup"
            element={
              <SetupCSR
                selectedScenario={selectedScenario}
                setSelectedScenario={setSelectedScenario}
                failureMode={failureMode}
                setFailureMode={setFailureMode}
                policyText={policyText}
                setPolicyText={setPolicyText}
                moduleSelections={moduleSelections}
                setModuleSelections={setModuleSelections}
              />
            }
          />
          <Route
            path="/chat"
            element={
              <MainInterface
                scenario={selectedScenario}
                failureMode={failureMode}
                policyText={policyText}
                participantId={participantId}
                moduleSelections={moduleSelections}
              />
            }
          />
        </Routes>
      </main>
    </div>
  );
}
