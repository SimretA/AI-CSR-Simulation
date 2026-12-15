const API_BASE = (import.meta.env.VITE_CSAT_API_BASE ?? "").replace(/\/+$/, "");

const STATUS_MESSAGES = {
  401: "Researcher sign-in required. Reload the page to sign in again.",
  413: "This request exceeds a limit. Start a new conversation.",
  422: "The configuration is invalid. Check the required fields.",
  429: "Too many requests right now. Wait a moment and try again.",
};

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function request(path, { body, method, signal } = {}) {
  const response = await fetch(`${API_BASE}/api/${path}`, {
    method: method ?? (body ? "POST" : "GET"),
    credentials: "include", // sends the researcher sign-in cookie
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
    signal,
  });

  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    const message =
      typeof data.detail === "string"
        ? data.detail
        : (STATUS_MESSAGES[response.status] ??
          "The request failed. Check the backend and try again.");
    throw new ApiError(message, response.status);
  }
  return response.json();
}

export const api = {
  defaults: (signal) => request("defaults", { signal }),
  health: (signal) => request("health", { signal }),
  compile: (configuration, signal) =>
    request("compile", { body: configuration, signal }),
  chat: (body, signal) => request("chat", { body, signal }),
};

export function errorText(error) {
  if (error instanceof TypeError)
    return "The backend is unreachable. Start it and try again.";
  return error instanceof Error
    ? error.message
    : "The request failed. Try again.";
}

// api call to get the scenarios
export const getScenarios = async () => {
  const response = await fetch(`${API_BASE}/api/scenarios`);
  const data = await response.json();
  return data;
};
