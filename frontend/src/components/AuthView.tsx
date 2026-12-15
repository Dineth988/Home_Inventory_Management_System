import { FormEvent, useState } from "react";
import { ApiError, api } from "../api/client";

interface AuthViewProps {
  onAuthenticated: () => Promise<void>;
}

export function AuthView({ onAuthenticated }: AuthViewProps) {
  const [mode, setMode] = useState<"login" | "signup">("login");
  const [fname, setFname] = useState("");
  const [lname, setLname] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      if (mode === "login") {
        await api.login({ email, password });
      } else {
        await api.signup({ fname, lname, email, password });
      }
      await onAuthenticated();
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError("Something went wrong. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="auth-shell">
      <div className="card auth-card">
        <h1>Home Inventory</h1>
        <p className="muted" style={{ marginTop: 0, marginBottom: "1rem" }}>
          {mode === "login" ? "Log in to manage your inventory." : "Create an account to get started."}
        </p>

        {error && <div className="alert-error">{error}</div>}

        <form className="stack" onSubmit={handleSubmit}>
          {mode === "signup" && (
            <div className="row">
              <div className="field" style={{ flex: 1 }}>
                <label htmlFor="fname">First name</label>
                <input
                  id="fname"
                  value={fname}
                  onChange={(e) => setFname(e.target.value)}
                  required
                  maxLength={50}
                />
              </div>
              <div className="field" style={{ flex: 1 }}>
                <label htmlFor="lname">Last name</label>
                <input
                  id="lname"
                  value={lname}
                  onChange={(e) => setLname(e.target.value)}
                  required
                  maxLength={50}
                />
              </div>
            </div>
          )}

          <div className="field">
            <label htmlFor="email">Email</label>
            <input
              id="email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </div>

          <div className="field">
            <label htmlFor="password">
              Password {mode === "signup" ? "(min 10 characters)" : ""}
            </label>
            <input
              id="password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              minLength={mode === "signup" ? 10 : 1}
            />
          </div>

          <button className="btn btn-primary" type="submit" disabled={submitting}>
            {submitting
              ? "Please wait..."
              : mode === "login"
                ? "Log in"
                : "Create account"}
          </button>
        </form>

        <div style={{ marginTop: "1rem", textAlign: "center" }}>
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => {
              setMode(mode === "login" ? "signup" : "login");
              setError(null);
            }}
          >
            {mode === "login" ? "Need an account? Sign up" : "Already have an account? Log in"}
          </button>
        </div>
      </div>
    </div>
  );
}
