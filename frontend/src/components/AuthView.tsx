import React, { useState } from "react";
import { Sparkles } from "lucide-react";
import { apiFetch } from "../api/client";
import type { User } from "../types";
import { Button } from "./ui/Button";
import { Card } from "./ui/Card";
import { Input } from "./ui/Input";

export const AuthView: React.FC<{ onAuthenticated: (u: User) => void }> = ({
  onAuthenticated,
}) => {
  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const endpoint =
        authMode === "login" ? "/api/v1/auth/login" : "/api/v1/auth/register";
      const res = await apiFetch<{ user: User }>(endpoint, {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      onAuthenticated(res.user);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <main
      style={{
        minHeight: "100vh",
        display: "grid",
        placeItems: "center",
        padding: 24,
        backgroundImage: "var(--header-glow)",
      }}
    >
      <Card variant="glass" style={{ width: "100%", maxWidth: 420, padding: 32 }}>
        <div className="row" style={{ marginBottom: 12 }}>
          <span className="brand-badge">
            <Sparkles size={15} />
          </span>
          <h1 style={{ margin: 0, fontSize: "var(--text-lg)" }}>SEO Intelligence Engine</h1>
        </div>
        <p className="muted" style={{ margin: "0 0 20px", fontSize: "var(--text-sm)" }}>
          {authMode === "login" ? "Sign in to your workspace" : "Create an account"}
        </p>
        {error && (
          <div
            role="alert"
            style={{
              padding: "10px 12px",
              borderRadius: "var(--radius-sm)",
              background: "rgba(239, 68, 68, 0.14)",
              border: "1px solid rgba(239, 68, 68, 0.35)",
              color: "var(--color-danger)",
              fontSize: "var(--text-sm)",
              marginBottom: 14,
            }}
          >
            {error}
          </div>
        )}
        <form onSubmit={handleSubmit} style={{ display: "grid", gap: 14 }}>
          <Input
            label="Email"
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@company.com"
          />
          <Input
            label="Password"
            type="password"
            required
            minLength={10}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="At least 10 characters"
          />
          <Button type="submit" variant="primary" loading={loading} style={{ width: "100%" }}>
            {authMode === "login" ? "Sign In" : "Create Account"}
          </Button>
        </form>
        <div className="row" style={{ justifyContent: "center", marginTop: 18, fontSize: "var(--text-xs)" }}>
          <span className="muted">
            {authMode === "login" ? "No account yet?" : "Already have an account?"}
          </span>
          <Button
            type="button"
            size="sm"
            variant="ghost"
            onClick={() => setAuthMode(authMode === "login" ? "register" : "login")}
          >
            {authMode === "login" ? "Register" : "Sign In"}
          </Button>
        </div>
      </Card>
    </main>
  );
};
