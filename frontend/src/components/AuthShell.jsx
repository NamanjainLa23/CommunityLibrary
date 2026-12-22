import { useEffect, useState } from "react";
import api from "../services/api";

/** Free hosting sleeps when idle: wake it, and only mention it if it is actually slow. */
export function useServerWake() {
  const [state, setState] = useState("checking"); // checking | slow | ready | down
  useEffect(() => {
    let cancelled = false;
    const slow = setTimeout(() => !cancelled && setState((s) => (s === "checking" ? "slow" : s)), 2500);
    (async () => {
      for (let i = 0; i < 20 && !cancelled; i++) {
        try {
          await api.get("/health");
          if (!cancelled) setState("ready");
          return;
        } catch {
          await new Promise((r) => setTimeout(r, 3000));
        }
      }
      if (!cancelled) setState("down");
    })();
    return () => { cancelled = true; clearTimeout(slow); };
  }, []);
  return state;
}

export default function AuthShell({ title, subtitle, server, error, children, footer }) {
  return (
    <div className="relative flex min-h-screen items-center justify-center overflow-hidden p-4">
      <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_top_left,_#f3d5b5_0%,_transparent_50%),radial-gradient(ellipse_at_bottom_right,_#c4ddd6_0%,_transparent_45%)]" />
      <div className="relative grid w-full max-w-5xl items-center gap-10 md:grid-cols-2">
        <div className="hidden px-4 md:block">
          <div className="mb-6 flex items-end gap-1.5" aria-hidden>
            {[["#7c2d12", 112], ["#1e3a5f", 132], ["#b45309", 96], ["#365314", 124], ["#9f1239", 108]].map(([c, h]) => (
              <div key={c} className="w-7 rounded-sm shadow-lg" style={{ background: c, height: h }} />
            ))}
          </div>
          <h1 className="font-serif text-5xl leading-tight">Books next door,<br />stories to share.</h1>
          <p className="mt-4 max-w-md text-lg text-muted">Borrow from neighbours, lend your shelf, and keep the stack circulating.</p>
        </div>
        <div className="card mx-auto w-full max-w-md p-8">
          <p className="text-xs uppercase tracking-[0.2em] text-muted">Community Library</p>
          <h2 className="mt-1 font-serif text-3xl">{title}</h2>
          <p className="mb-5 mt-1 text-sm text-muted">{subtitle}</p>
          {error && <div role="alert" className="mb-4 rounded-xl border border-red-100 bg-red-50 p-3 text-sm text-red-800">{error}</div>}
          {(server === "slow" || server === "down") && (
            <div role="status" className="mb-4 rounded-xl border border-amber-100 bg-amber-50 p-3 text-sm text-amber-900">
              {server === "slow" ? "The server was asleep. Waking it can take about 40 seconds." : "The server isn't responding. Please try again in a minute."}
            </div>
          )}
          {children}
          <p className="mt-6 text-center text-sm text-muted">{footer}</p>
        </div>
      </div>
    </div>
  );
}

export function Field({ label, ...props }) {
  return (
    <label className="block text-sm font-medium text-muted">
      {label}
      <input className="input mt-1 text-ink" {...props} />
    </label>
  );
}

export function PasswordField(props) {
  const [show, setShow] = useState(false);
  return (
    <div className="relative">
      <Field {...props} type={show ? "text" : "password"} />
      <button type="button" onClick={() => setShow((v) => !v)} className="absolute bottom-3 right-3 text-sm text-accent">
        {show ? "Hide" : "Show"}
      </button>
    </div>
  );
}
