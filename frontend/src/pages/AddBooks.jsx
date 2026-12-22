import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Badge, Cover, Loading, PageHeader, Tabs } from "../components/ui";
import { useUi } from "../context/ui";
import api, { errorMessage } from "../services/api";
import { isValidIsbn } from "../utils/isbn";

const Scanner = lazy(() => import("../components/Scanner")); // large decoder library

export default function AddBooks() {
  const [params, setParams] = useSearchParams();
  const mode = params.get("mode") || "isbn";
  const [isPublic, setPublic] = useState(true);

  return (
    <div className="max-w-2xl">
      <PageHeader title="Add books" subtitle="Put your books on your shelf." />
      <Tabs value={mode} onChange={(m) => setParams({ mode: m }, { replace: true })} tabs={[
        { key: "isbn", label: "ISBN" }, { key: "scan", label: "Scan" },
        { key: "bulk", label: "Bulk upload" }, { key: "manual", label: "Manual" },
      ]} />
      <label className="mb-4 flex items-start gap-3 text-sm">
        <input type="checkbox" className="mt-0.5 h-4 w-4 accent-accent" checked={isPublic} onChange={(e) => setPublic(e.target.checked)} />
        <span>
          <b>Public</b>: signed-in users can see it in community previews, without your name. Only members can borrow.
          <span className="block text-muted">Unticked books are visible only to you.</span>
        </span>
      </label>
      {(mode === "isbn" || mode === "scan") && <ByIsbn key={mode} scan={mode === "scan"} isPublic={isPublic} />}
      {mode === "bulk" && <Bulk isPublic={isPublic} />}
      {mode === "manual" && <Manual isPublic={isPublic} />}
    </div>
  );
}

function ByIsbn({ scan, isPublic }) {
  const [isbn, setIsbn] = useState("");
  const [preview, setPreview] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const { toast } = useUi();

  const lookup = async (code) => {
    setIsbn(code); setError(""); setPreview(null);
    if (!isValidIsbn(code)) return setError("That is not a valid ISBN-10 or ISBN-13. Check the digits.");
    setBusy(true);
    try {
      setPreview((await api.get("/books/lookup", { params: { isbn: code } })).data);
    } catch (e) {
      setError(errorMessage(e, "Lookup failed"));
    } finally {
      setBusy(false);
    }
  };

  const add = async () => {
    setBusy(true); setError("");
    try {
      await api.post("/books/by-isbn", { isbn: preview.isbn, is_public: isPublic, allow_duplicate: preview.already_owned });
      toast(`Added “${preview.title}”`);
      setPreview(null); setIsbn("");
    } catch (e) {
      setError(errorMessage(e, "Couldn't add the book"));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="card space-y-3 p-4">
        {scan && <Suspense fallback={<p className="text-sm text-muted">Loading scanner…</p>}><Scanner onIsbn={lookup} /></Suspense>}
        <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); lookup(isbn); }}>
          <input className="input" inputMode="text" aria-label="ISBN" placeholder={scan ? "…or type the ISBN" : "ISBN, e.g. 9780306406157"} value={isbn} onChange={(e) => setIsbn(e.target.value)} />
          <button className="btn-primary shrink-0" disabled={busy || !isbn.trim()}>Find</button>
        </form>
        {error && (
          <p role="alert" className="text-sm text-red-700">
            {error} <Link to="/add?mode=manual" className="underline">Add manually</Link>
          </p>
        )}
      </div>
      {busy && !preview && <Loading />}
      {preview && (
        <div className="card flex gap-4 p-4">
          <Cover src={preview.image_url} title={preview.title} className="h-36 w-24" />
          <div className="min-w-0 flex-1">
            <p className="font-serif text-xl leading-snug">{preview.title}</p>
            <p className="text-sm text-muted">{preview.author || "Unknown author"}</p>
            {preview.description && <p className="mt-2 line-clamp-3 text-sm">{preview.description}</p>}
            {preview.already_owned && <p className="mt-2"><Badge tone="amber">Already on your shelf</Badge></p>}
            <div className="mt-3 flex gap-2">
              <button className="btn-primary" disabled={busy} onClick={add}>{preview.already_owned ? "Add another copy" : "Add to my shelf"}</button>
              <button className="btn-secondary" onClick={() => setPreview(null)}>Not this one</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

const RESULT = { added: ["green", "Added"], owned: ["gray", "Already on shelf"], failed: ["red", "Failed"], invalid: ["red", "Skipped"], ready: ["blue", "Ready"] };

function Bulk({ isPublic }) {
  const [rows, setRows] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const stop = useRef(false);
  const { toast } = useUi();

  useEffect(() => () => { stop.current = true; }, []); // leaving the page stops the import

  const template = async () => {
    try {
      const res = await api.get("/books/bulk/template", { responseType: "blob" });
      const url = URL.createObjectURL(res.data);
      const a = Object.assign(document.createElement("a"), { href: url, download: "books-template.xlsx" });
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (e) {
      toast(errorMessage(e, "Couldn't download the template"), "error");
    }
  };

  const upload = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setError(""); setRows([]); setBusy(true);
    try {
      const data = new FormData();
      data.append("file", file);
      const res = await api.post("/books/bulk/parse", data);
      setRows(res.data.map((r) => ({ ...r, state: r.isbn ? "ready" : "invalid", note: r.error })));
    } catch (err) {
      setError(errorMessage(err, "Couldn't read the file"));
    } finally {
      setBusy(false);
    }
  };

  const pending = rows.filter((r) => r.state === "ready" || r.state === "failed");
  const added = rows.filter((r) => r.state === "added").length;

  const run = async () => {
    stop.current = false;
    setBusy(true);
    const update = (row, patch) => setRows((all) => all.map((r) => (r.row === row ? { ...r, ...patch } : r)));
    for (const item of pending) {
      if (stop.current) break;
      try {
        const res = await api.post("/books/by-isbn", { isbn: item.isbn, is_public: isPublic });
        update(item.row, { state: "added", note: res.data.title });
      } catch (e) {
        update(item.row, e.response?.status === 409 ? { state: "owned", note: "" } : { state: "failed", note: errorMessage(e) });
      }
    }
    setBusy(false);
  };

  return (
    <div className="space-y-4">
      <div className="card p-4">
        <p className="text-sm">Upload an Excel (.xlsx) or CSV file with a column headed <b>ISBN</b>, up to 500 books.</p>
        <div className="mt-3 flex flex-wrap gap-2">
          <button className="btn-secondary" onClick={template}>Download template</button>
          <label className={`btn-primary focus-within:ring-2 focus-within:ring-ink ${busy ? "opacity-50" : "cursor-pointer"}`}>
            Choose file
            <input type="file" accept=".xlsx,.csv,.txt" className="sr-only" disabled={busy} onChange={upload} />
          </label>
        </div>
        {error && <p role="alert" className="mt-2 text-sm text-red-700">{error}</p>}
      </div>
      {rows.length > 0 && (
        <div className="card p-4">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <p className="text-sm" role="status">{rows.length} rows · {added} added · {pending.length} to import</p>
            {busy ? (
              <button className="btn-secondary" onClick={() => { stop.current = true; }}>Stop</button>
            ) : pending.length > 0 ? (
              <button className="btn-primary" onClick={run}>
                {pending.some((r) => r.state === "failed") ? "Retry / continue" : `Import ${pending.length} books`}
              </button>
            ) : (
              <Link to="/library" className="btn-primary">View my shelf</Link>
            )}
          </div>
          <ul className="max-h-96 divide-y divide-line overflow-y-auto text-sm">
            {rows.map((r) => (
              <li key={r.row} className="flex items-center gap-3 py-2">
                <span className="w-8 shrink-0 text-muted">{r.row}</span>
                <span className="min-w-0 flex-1">
                  <span className="block truncate">{r.isbn || r.raw}</span>
                  {r.note && <span className="block text-xs text-muted">{r.note}</span>}
                </span>
                <Badge tone={RESULT[r.state][0]}>{RESULT[r.state][1]}</Badge>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

const BLANK = { title: "", author: "", isbn: "", description: "", image_url: "" };

function Manual({ isPublic }) {
  const [form, setForm] = useState(BLANK);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const { toast } = useUi();
  const bind = (key) => ({ value: form[key], onChange: (e) => setForm({ ...form, [key]: e.target.value }) });

  const submit = async (e) => {
    e.preventDefault();
    setError(""); setBusy(true);
    try {
      await api.post("/books/", { ...form, is_public: isPublic });
      toast(`Added “${form.title.trim()}”`);
      setForm(BLANK);
    } catch (err) {
      setError(errorMessage(err, "Couldn't add the book"));
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="card space-y-3 p-4">
      {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
      <input className="input" aria-label="Title" placeholder="Title *" required maxLength={300} {...bind("title")} />
      <input className="input" aria-label="Author" placeholder="Author" maxLength={300} {...bind("author")} />
      <input className="input" aria-label="ISBN" placeholder="ISBN (optional)" {...bind("isbn")} />
      <input className="input" aria-label="Cover image link" placeholder="Cover image link (optional)" type="url" {...bind("image_url")} />
      <textarea className="input" aria-label="Description" placeholder="Description" rows={3} maxLength={5000} {...bind("description")} />
      <button className="btn-primary" disabled={busy}>Add to my shelf</button>
    </form>
  );
}
