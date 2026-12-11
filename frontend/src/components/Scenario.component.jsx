import { useEffect, useState } from "react";
import { errorText, getScenarios } from "../api";

export default function Scenario({ selectedScenario, setSelectedScenario }) {
  const [scenarios, setScenarios] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    const controller = new AbortController();
    getScenarios(controller.signal)
      .then(setScenarios)
      .catch((err) => {
        if (!controller.signal.aborted) setError(errorText(err));
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, []);

  return (
    <div>
      <h2>Scenario</h2>

      {loading && <p>Loading scenarios…</p>}
      {error && <p role="alert">{error}</p>}

      {!loading && !error && (
        <>
          <select
            value={selectedScenario?.id ?? ""}
            onChange={(e) =>
              setSelectedScenario(
                scenarios.find((scenario) => scenario.id === e.target.value),
              )
            }
            aria-label="Scenario"
          >
            {scenarios.map((scenario) => (
              <option key={scenario.id} value={scenario.id}>
                {scenario.name}
              </option>
            ))}
          </select>

          {selectedScenario && (
            <p style={{ whiteSpace: "pre-wrap" }}>
              {selectedScenario.customerBrief}
            </p>
          )}
        </>
      )}
    </div>
  );
}
