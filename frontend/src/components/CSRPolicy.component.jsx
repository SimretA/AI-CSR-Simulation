import { useEffect, useState } from "react";
import { api, errorText } from "../api";
import "./CSRPolicy.style.css";

// policyText is the policy the CSR is given. It starts as null and is loaded from the default configuration.
export default function CSRPolicy({ policyText, setPolicyText }) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState("");
  const [error, setError] = useState(null);

  useEffect(() => {
    if (policyText !== null) return;
    const controller = new AbortController();
    api
      .defaults(controller.signal)
      .then(({ configuration }) => setPolicyText(configuration.policyText ?? ""))
      .catch((err) => {
        if (!controller.signal.aborted) setError(errorText(err));
      });
    return () => controller.abort();
  }, [policyText, setPolicyText]);

  const startEditing = () => {
    setDraft(policyText);
    setEditing(true);
  };

  const onApplyPolicy = () => {
    setPolicyText(draft);
    setEditing(false);
  };

  return (
    <section className="policy-section">
      <h2 className="policy-title">CSR Policy</h2>

      {error && <p role="alert">{error}</p>}
      {!error && policyText === null && <p>Loading policy…</p>}

      {policyText !== null && (
        <div className="policy-content">
          {!editing && (
            <div className="policy-mode-toggle">
              <button onClick={startEditing}>Edit</button>
            </div>
          )}

          {editing ? (
            <textarea
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              rows={24}
              className="policy-body"
            />
          ) : (
            <p className="policy-body">{policyText}</p>
          )}
        </div>
      )}

      {/* apply policy button */}
      {editing && (
        <button className="apply-policy-button" onClick={onApplyPolicy}>
          Apply Policy
        </button>
      )}
    </section>
  );
}
