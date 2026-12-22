import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import AuthShell, { Field, PasswordField, useServerWake } from "../components/AuthShell";
import api, { errorMessage } from "../services/api";
import { saveToken } from "../services/auth";

export default function Signup() {
  const [form, setForm] = useState({ first_name: "", last_name: "", username: "", email: "", mobile: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const server = useServerWake();
  const navigate = useNavigate();

  const bind = (key) => ({ value: form[key], onChange: (e) => setForm({ ...form, [key]: e.target.value }) });

  const submit = async (e) => {
    e.preventDefault();
    setError(""); setBusy(true);
    try {
      await api.post("/auth/signup", form);
      const res = await api.post("/auth/login", { mobile: form.mobile, password: form.password });
      saveToken(res.data);
      navigate("/communities", { replace: true }); // first step for a new member
    } catch (err) {
      setError(errorMessage(err, "Signup failed"));
      setBusy(false);
    }
  };

  return (
    <AuthShell
      title="Create your card"
      subtitle="Your number is shared only with people you're swapping a book with."
      server={server}
      error={error}
      footer={<>Already have an account? <Link to="/login" className="font-medium text-accent underline">Sign in</Link></>}
    >
      <form onSubmit={submit} className="space-y-3">
        <div className="grid grid-cols-2 gap-3">
          <Field label="First name" autoComplete="given-name" maxLength={60} {...bind("first_name")} />
          <Field label="Last name" autoComplete="family-name" maxLength={60} {...bind("last_name")} />
        </div>
        <Field label="Username" autoComplete="username" minLength={3} maxLength={30} pattern="[A-Za-z0-9_.\-]+" title="Letters, numbers, dot, dash or underscore" required {...bind("username")} />
        <Field label="Email" type="email" autoComplete="email" required {...bind("email")} />
        <Field label="Mobile number" type="tel" autoComplete="tel" required {...bind("mobile")} />
        <PasswordField label="Password (at least 8 characters)" autoComplete="new-password" minLength={8} maxLength={72} required {...bind("password")} />
        <button className="btn-primary w-full py-3" disabled={busy || server !== "ready"}>
          {busy ? "Creating…" : "Create account"}
        </button>
      </form>
    </AuthShell>
  );
}
