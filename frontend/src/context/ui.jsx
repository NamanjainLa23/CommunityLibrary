/* Toasts and confirm dialogs, replacing window.alert / window.confirm. */
import { createContext, useCallback, useContext, useRef, useState } from "react";
import { Modal } from "../components/ui";

const UiContext = createContext(null);
export const useUi = () => useContext(UiContext);

export function UiProvider({ children }) {
  const [toasts, setToasts] = useState([]);
  const [ask, setAsk] = useState(null);
  const nextId = useRef(0);

  const toast = useCallback((message, kind = "success") => {
    const id = ++nextId.current;
    setToasts((t) => [...t.slice(-2), { id, message, kind }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 4500);
  }, []);

  const confirm = useCallback((options) => new Promise((resolve) => setAsk({ ...options, resolve })), []);

  const answer = (value) => {
    ask.resolve(value);
    setAsk(null);
  };

  return (
    <UiContext.Provider value={{ toast, confirm }}>
      {children}
      <div aria-live="polite" className="pointer-events-none fixed inset-x-0 bottom-20 z-50 flex flex-col items-center gap-2 px-4 md:bottom-6">
        {toasts.map((t) => (
          <div key={t.id} className={`pointer-events-auto max-w-sm rounded-xl px-4 py-3 text-sm text-white shadow-lg ${t.kind === "error" ? "bg-red-800" : "bg-ink"}`}>
            {t.message}
          </div>
        ))}
      </div>
      {ask && (
        <Modal title={ask.title} onClose={() => answer(false)}>
          {ask.body && <p className="text-sm text-muted">{ask.body}</p>}
          <div className="mt-5 flex justify-end gap-2">
            <button className="btn-secondary" onClick={() => answer(false)}>Not now</button>
            <button className={ask.danger ? "btn bg-red-700 text-white hover:bg-red-800" : "btn-primary"} onClick={() => answer(true)}>
              {ask.action || "Confirm"}
            </button>
          </div>
        </Modal>
      )}
    </UiContext.Provider>
  );
}
