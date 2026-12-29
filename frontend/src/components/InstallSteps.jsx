const GUIDES = [
  { id: "ios", title: "iPhone or iPad (Safari)", steps: [
    "Open this page in Safari.",
    "Tap the Share button (the square with an arrow).",
    "Scroll down and tap Add to Home Screen.",
    "Tap Add, then open the app from the new icon and sign in.",
  ] },
  { id: "android", title: "Android (Chrome)", steps: [
    "Open this page in Chrome.",
    "Tap the ⋮ menu at the top right.",
    "Tap Add to Home screen or Install app.",
    "Tap Install, then open the app from the new icon.",
  ] },
];

export default function InstallSteps() {
  const installed = window.matchMedia("(display-mode: standalone)").matches || window.navigator.standalone;
  if (installed) return null;

  // show the visitor's own phone first
  const guides = /android/i.test(navigator.userAgent) ? [...GUIDES].reverse() : GUIDES;

  return (
    <details className="mt-5 rounded-xl border border-line bg-paper p-3 text-sm">
      <summary className="cursor-pointer font-medium text-accent">📱 Install this app on your phone</summary>
      {guides.map((g) => (
        <div key={g.id} className="mt-3">
          <p className="font-medium text-ink">{g.title}</p>
          <ol className="mt-1 list-decimal space-y-1 pl-5 text-muted">
            {g.steps.map((s) => <li key={s}>{s}</li>)}
          </ol>
        </div>
      ))}
    </details>
  );
}