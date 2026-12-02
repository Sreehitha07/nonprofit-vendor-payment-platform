import { useState } from "react";
import {
  Navigate,
  useNavigate,
} from "react-router";

import { useAuth } from "../context/AuthContext";

function LoginPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] =
    useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] =
    useState(false);

  const { user, login } = useAuth();
  const navigate = useNavigate();

  if (user) {
    return (
      <Navigate
        to="/dashboard"
        replace
      />
    );
  }

  const handleSubmit = async (event) => {
    event.preventDefault();

    setError("");
    setSubmitting(true);

    try {
      await login(email, password);
      navigate("/dashboard");
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main className="login-page">
      <section className="login-brand-panel">
        <div className="login-brand-content">
          <div className="login-brand-mark">
            NP
          </div>

          <p className="login-eyebrow">
            Nonprofit Operations
          </p>

          <h1>
            Vendor Payment &
            Transparency Platform
          </h1>

          <p className="login-description">
            Manage vendors, invoices,
            approvals, payments, and
            AI-assisted invoice reviews
            from one secure workspace.
          </p>

          <div className="login-feature-list">
            <span>
              ✓ Invoice review workflows
            </span>
            <span>
              ✓ AI-assisted risk analysis
            </span>
            <span>
              ✓ Policy-grounded RAG
              recommendations
            </span>
            <span>
              ✓ Payment and audit tracking
            </span>
          </div>
        </div>
      </section>

      <section className="login-form-panel">
        <div className="login-card">
          <div className="login-card-header">
            <p className="login-eyebrow">
              Welcome back
            </p>

            <h2>Sign in to your account</h2>

            <p>
              Enter your credentials to
              access the platform.
            </p>
          </div>

          <form
            className="login-form"
            onSubmit={handleSubmit}
          >
            <div className="login-field">
              <label htmlFor="email">
                Email address
              </label>

              <input
                id="email"
                type="email"
                placeholder="name@example.com"
                value={email}
                onChange={(event) =>
                  setEmail(
                    event.target.value
                  )
                }
                autoComplete="email"
                required
              />
            </div>

            <div className="login-field">
              <label htmlFor="password">
                Password
              </label>

              <input
                id="password"
                type="password"
                placeholder="Enter your password"
                value={password}
                onChange={(event) =>
                  setPassword(
                    event.target.value
                  )
                }
                autoComplete="current-password"
                required
              />
            </div>

            {error && (
              <div
                className="error-message login-error"
                role="alert"
              >
                {error}
              </div>
            )}

            <button
              className="login-submit-button"
              type="submit"
              disabled={submitting}
            >
              {submitting
                ? "Signing in..."
                : "Sign In"}
            </button>
          </form>

          <p className="login-security-note">
            Authorized users only. Financial
            decisions remain subject to human
            review and approval.
          </p>
        </div>
      </section>
    </main>
  );
}

export default LoginPage;