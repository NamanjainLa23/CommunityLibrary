import { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import AuthShell, { Field, PasswordField, useServerWake } from "../components/AuthShell";
import api, { errorMessage } from "../services/api";
import { loadToken, saveToken } from "../services/auth";
import InstallSteps from "../components/InstallSteps";

export default function Login() {
  const [form, setForm] = useState({ mobile: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const server = useServerWake();
  const navigate = useNavigate();
  const { state } = useLocation();

  if (loadToken()) return <Navigate to={state?.from || "/discover"} replace />;

  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    setError(""); setBusy(true);
    try {
      const res = await api.post("/auth/login", form);
      saveToken(res.data);
      navigate(state?.from || "/discover", { replace: true });
    } catch (err) {
      setError(errorMessage(err, "Login failed"));
      setBusy(false);
    }
  };

  return (
    <AuthShell
      title="Welcome back"
      subtitle="Sign in with your mobile number and password."
      server={server}
      error={error || (state?.expired ? "Your session ended. Please sign in again." : "")}
      footer={<>New here? <Link to="/signup" className="font-medium text-accent underline">Get a library card</Link></>}
    >
      <form onSubmit={submit} className="space-y-4">
        <Field label="Mobile number" type="tel" autoComplete="username" value={form.mobile} onChange={set("mobile")} required />
        <PasswordField label="Password" autoComplete="current-password" value={form.password} onChange={set("password")} required />
        <Link to="/forgot-password" className="block text-right text-sm text-accent underline">Forgot password?</Link>
        <button className="btn-primary w-full py-3" disabled={busy || server !== "ready"}>
          {busy ? "Signing in…" : server === "ready" ? "Open the library" : "Connecting…"}
        </button>
      </form>
      <InstallSteps />
    </AuthShell>
  );
}
