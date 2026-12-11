import { useEffect, useState } from "react";
import { api, errorText } from "../api";
import "./CSRFailures.style.css";

// failureMode is { failure, afterFailure }: the selected option keys, with failure null for None
// and afterFailure null for the default from the configuration.
export default function CSRFailures({ failureMode, setFailureMode }) {
  const [modules, setModules] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    const controller = new AbortController();
    api
      .defaults(controller.signal)
      .then(({ configuration }) =>
        setModules({
          failure: configuration.failure,
          recovery: configuration.failureRecovery,
        }),
      )
      .catch((err) => {
        if (!controller.signal.aborted) setError(errorText(err));
      });
    return () => controller.abort();
  }, []);

  if (error) return <p role="alert">{error}</p>;
  if (!modules) return <p>Loading failure modes…</p>;

  const { failure, recovery } = modules;
  const recoveryApplies = recovery.appliesTo.includes(failureMode.failure);
  const pairedFailures = recovery.appliesTo
    .map(
      (key) =>
        failure.options.find((option) => option.key === key)?.label ?? key,
    )
    .join(" or ");

  return (
    <div className="csr-failures">
      <h2>Failure mode</h2>

      <label className="csr-failures-field">
        <span>{failure.name}</span>
        <select
          value={failureMode.failure ?? ""}
          onChange={(e) =>
            setFailureMode({ ...failureMode, failure: e.target.value || null })
          }
        >
          <option value="">None</option>
          {failure.options.map((option) => (
            <option key={option.key} value={option.key}>
              {option.label}
            </option>
          ))}
        </select>
      </label>

      <label className="csr-failures-field">
        <span>{recovery.name}</span>
        <select
          value={failureMode.afterFailure ?? recovery.selectedOption}
          onChange={(e) =>
            setFailureMode({ ...failureMode, afterFailure: e.target.value })
          }
          disabled={!recoveryApplies}
        >
          {recovery.options.map((option) => (
            <option key={option.key} value={option.key}>
              {option.label}
            </option>
          ))}
        </select>
      </label>
    </div>
  );
}
