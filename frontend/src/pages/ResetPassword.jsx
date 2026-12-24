import { useState } from "react";
import { Link, useLocation } from "react-router-dom";
import AuthShell, { PasswordField, useServerWake } from "../components/AuthShell";
import api, { errorMessage } from "../services/api";
import { clearToken } from "../services/auth";

export default function ResetPassword() {
  const token = new URLSearchParams(useLocation().hash.slice(1)).get("token");
  const [password, setPassword] = useState("");
  const [done, setDone] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const server = useServerWake();

  const submit = async (e) => {
    e.preventDefault();
    setError(""); setBusy(true);
    try {
      await api.post("/auth/reset-password", { token, password });
      clearToken();
      setDone(true);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthShell title="New password" subtitle="Choose at least 8 characters." server={server}
      error={error || (!token ? "This link is incomplete. Request a new one." : "")}
      footer={<Link to="/forgot-password" className="text-accent underline">Request a new link</Link>}>
      {done ? (
        <p role="status">Password updated. <Link to="/login" className="text-accent underline">Sign in</Link></p>
      ) : (
        <form onSubmit={submit} className="space-y-4">
          <PasswordField label="New password" autoComplete="new-password" minLength={8} maxLength={72} value={password} onChange={(e) => setPassword(e.target.value)} required />
          <button className="btn-primary w-full py-3" disabled={busy || !token || server !== "ready"}>
            {busy ? "Saving…" : "Set password"}
          </button>
        </form>
      )}
    </AuthShell>
  );
}