import { useState } from "react";
import { Link } from "react-router-dom";
import AuthShell, { Field, useServerWake } from "../components/AuthShell";
import api, { errorMessage } from "../services/api";

export default function ForgotPassword() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const server = useServerWake();

  const submit = async (e) => {
    e.preventDefault();
    setError(""); setBusy(true);
    try {
      setSent((await api.post("/auth/forgot-password", { email })).data.message);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthShell title="Forgot password?" subtitle="We'll email you a link to set a new one." server={server} error={error}
      footer={<Link to="/login" className="text-accent underline">Back to sign in</Link>}>
      {sent ? (
        <p role="status" className="text-sm">{sent} Check your spam folder too.</p>
      ) : (
        <form onSubmit={submit} className="space-y-4">
          <Field label="Email" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
          <button className="btn-primary w-full py-3" disabled={busy || server !== "ready"}>
            {busy ? "Sending…" : "Send reset link"}
          </button>
        </form>
      )}
    </AuthShell>
  );
}