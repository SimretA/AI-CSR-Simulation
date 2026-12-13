import { useEffect, useState } from "react";
import { api, errorText } from "../api";
import "./BehavioralModules.style.css";

// moduleSelections maps module id → option key, or null when that module is off.
export default function BehavioralModules({
  moduleSelections,
  setModuleSelections,
}) {
  const [modules, setModules] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    const controller = new AbortController();
    api
      .defaults(controller.signal)
      .then(({ configuration }) => setModules(configuration.modules))
      .catch((err) => {
        if (!controller.signal.aborted) setError(errorText(err));
      });
    return () => controller.abort();
  }, []);

  if (error) return <p role="alert">{error}</p>;
  if (!modules) return <p>Loading behavioral modules…</p>;

  return (
    <div className="behavioral-modules">
      <br />
      <br />
      <h2>Behavioral modules</h2>
      <p className="behavioral-modules-help">
        Optional how-the-CSR-communicates settings. Off by default. Scripted
        failures are chosen separately under Failure mode.
      </p>

      {modules.map((module) => {
        const selected = moduleSelections[module.id] ?? null;
        return (
          <fieldset key={module.id} className="behavioral-module">
            <legend>{module.name}</legend>
            <p className="behavioral-module-definition">{module.definition}</p>
            <div className="behavioral-module-choices">
              <button
                type="button"
                className={
                  selected === null
                    ? "behavioral-module-choice active"
                    : "behavioral-module-choice"
                }
                onClick={() =>
                  setModuleSelections({
                    ...moduleSelections,
                    [module.id]: null,
                  })
                }
              >
                Off
              </button>
              {module.options.map((option) => (
                <button
                  key={option.key}
                  type="button"
                  className={
                    selected === option.key
                      ? "behavioral-module-choice active"
                      : "behavioral-module-choice"
                  }
                  onClick={() =>
                    setModuleSelections({
                      ...moduleSelections,
                      [module.id]: option.key,
                    })
                  }
                >
                  {option.label}
                </button>
              ))}
            </div>
          </fieldset>
        );
      })}
      <br />
      <br />
    </div>
  );
}
