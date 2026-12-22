import { useEffect, useRef } from "react";

export function Modal({ title, onClose, children }) {
  const ref = useRef(null);
  useEffect(() => {
    const dialog = ref.current;
    if (!dialog.open) dialog.showModal(); // native focus trap and Escape handling
  }, []);
  return (
    <dialog
      ref={ref}
      aria-label={title}
      onCancel={(e) => { e.preventDefault(); onClose(); }}
      onClick={(e) => e.target === ref.current && onClose()}
      className="m-auto w-[calc(100%-2rem)] max-w-md rounded-3xl border border-line bg-page p-0 text-ink shadow-xl backdrop:bg-ink/40"
    >
      <div className="p-6">
        <h2 className="mb-2 font-serif text-xl">{title}</h2>
        {children}
      </div>
    </dialog>
  );
}

export function PageHeader({ title, subtitle, children }) {
  return (
    <header className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="font-serif text-3xl">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-muted">{subtitle}</p>}
      </div>
      {children}
    </header>
  );
}

export function Tabs({ tabs, value, onChange }) {
  return (
    <div role="tablist" className="mb-4 flex gap-2 overflow-x-auto pb-1">
      {tabs.map((t) => (
        <button
          key={t.key}
          role="tab"
          aria-selected={value === t.key}
          onClick={() => onChange(t.key)}
          className={`btn shrink-0 ${value === t.key ? "bg-ink text-page" : "border border-line bg-page text-muted hover:text-ink"}`}
        >
          {t.label}
          {t.count > 0 && <Count n={t.count} />}
        </button>
      ))}
    </div>
  );
}

export const Count = ({ n }) => (
  <span className="inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-accent px-1.5 text-xs font-semibold text-white">
    {n > 99 ? "99+" : n}
  </span>
);

const TONES = {
  green: "bg-emerald-100 text-emerald-800",
  amber: "bg-amber-100 text-amber-900",
  blue: "bg-sky-100 text-sky-800",
  red: "bg-red-100 text-red-800",
  gray: "bg-stone-200 text-stone-700",
};

export const Badge = ({ tone = "gray", children }) => (
  <span className={`inline-block rounded-full px-2.5 py-0.5 text-xs font-medium ${TONES[tone]}`}>{children}</span>
);

const SPINES = ["#7c2d12", "#1e3a5f", "#b45309", "#365314", "#9f1239", "#4c1d95"];

export function Cover({ src, title, className = "h-24 w-16" }) {
  const hue = SPINES[[...(title || "")].reduce((a, c) => a + c.charCodeAt(0), 0) % SPINES.length];
  return (
    <div className={`${className} relative shrink-0 overflow-hidden rounded-md shadow`} style={{ background: hue }}>
      <span aria-hidden className="absolute inset-0 line-clamp-4 p-1.5 font-serif text-[10px] leading-tight text-white/90">{title}</span>
      {src && <img src={src} alt="" loading="lazy" className="relative h-full w-full object-cover" onError={(e) => e.currentTarget.remove()} />}
    </div>
  );
}

export function Empty({ title, children }) {
  return (
    <div className="rounded-2xl border border-dashed border-line px-6 py-10 text-center">
      <p className="font-serif text-lg">{title}</p>
      {children && <div className="mt-2 text-sm text-muted">{children}</div>}
    </div>
  );
}

export const Loading = () => (
  <div role="status" aria-label="Loading" className="space-y-3">
    {[0, 1, 2].map((i) => <div key={i} className="h-28 animate-pulse rounded-2xl bg-line/50" />)}
  </div>
);

export function LoadState({ loading, error, onRetry, children }) {
  if (loading) return <Loading />;
  if (error) {
    return (
      <Empty title="Couldn't load this">
        <p>{error}</p>
        <button className="btn-secondary mt-3" onClick={onRetry}>Try again</button>
      </Empty>
    );
  }
  return children;
}
