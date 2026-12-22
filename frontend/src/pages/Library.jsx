import { useState } from "react";
import { Link } from "react-router-dom";
import { Badge, Cover, Empty, LoadState, Modal, PageHeader, Tabs } from "../components/ui";
import { useUi } from "../context/ui";
import { useLoad } from "../hooks";
import api, { errorMessage } from "../services/api";
import { formatIsbn } from "../utils/isbn";

const FILTERS = {
  all: () => true,
  public: (b) => b.is_public,
  private: (b) => !b.is_public,
  lent: (b) => ["completed", "return_requested"].includes(b.loan_status),
};

export default function Library() {
  const [filter, setFilter] = useState("all");
  const [text, setText] = useState("");
  const [editing, setEditing] = useState(null);
  const [busyId, setBusyId] = useState(null);
  const { toast, confirm } = useUi();
  const books = useLoad(async () => (await api.get("/books/me")).data);
  const all = books.data || [];

  const needle = text.trim().toLowerCase();
  const shown = all.filter(FILTERS[filter]).filter((b) => !needle || `${b.title} ${b.author} ${b.isbn}`.toLowerCase().includes(needle));

  const run = async (book, action, success) => {
    setBusyId(book.id);
    try {
      await action();
      toast(success);
      await books.reload();
    } catch (e) {
      toast(errorMessage(e), "error");
    } finally {
      setBusyId(null);
    }
  };

  const toggle = async (book) => {
    if (book.is_public && book.pending_requests > 0) {
      const ok = await confirm({ title: "Make this book private?", body: `${book.pending_requests} pending request(s) will be declined.`, action: "Make private" });
      if (!ok) return;
    }
    run(book, () => api.put(`/books/${book.id}`, { is_public: !book.is_public }), book.is_public ? "Now private" : "Now visible to your communities");
  };

  const remove = async (book) => {
    const ok = await confirm({ title: `Remove “${book.title}”?`, body: "This also removes its borrowing history.", action: "Remove", danger: true });
    if (ok) run(book, () => api.delete(`/books/${book.id}`), "Book removed");
  };

  return (
    <>
      <PageHeader title="My shelf" subtitle={`${all.length} book${all.length === 1 ? "" : "s"}`}>
        <Link to="/add" className="btn-primary">Add books</Link>
      </PageHeader>
      <LoadState loading={books.loading} error={books.error} onRetry={books.reload}>
        {all.length === 0 ? (
          <Empty title="Your shelf is empty">
            <p>Scan a barcode, type an ISBN, or upload a spreadsheet.</p>
            <Link to="/add" className="btn-primary mt-4">Add your first book</Link>
          </Empty>
        ) : (
          <>
            <Tabs value={filter} onChange={setFilter} tabs={[
              { key: "all", label: "All" }, { key: "public", label: "Public" },
              { key: "private", label: "Private" }, { key: "lent", label: "Lent out" },
            ]} />
            <input type="search" className="input mb-3" placeholder="Filter your shelf" aria-label="Filter your shelf" value={text} onChange={(e) => setText(e.target.value)} />
            {shown.length === 0 && <Empty title="Nothing here" />}
            <ul className="grid gap-3 sm:grid-cols-2">
              {shown.map((b) => {
                const out = FILTERS.lent(b);
                return (
                  <li key={b.id} className="card flex gap-3 p-3">
                    <Cover src={b.image_url} title={b.title} className="h-32 w-22" />
                    <div className="flex min-w-0 flex-1 flex-col">
                      <p className="line-clamp-2 font-serif text-lg leading-snug">{b.title}</p>
                      <p className="truncate text-sm text-muted">{b.author}</p>
                      {b.isbn && <p className="truncate text-xs text-muted">ISBN {formatIsbn(b.isbn)}</p>}
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        <Badge tone={b.is_public ? "green" : "gray"}>{b.is_public ? "Public" : "Private"}</Badge>
                        {out && <Badge tone="blue">With {b.lent_to}</Badge>}
                        {b.loan_status === "return_requested" && <Badge tone="amber">Return requested</Badge>}
                        {b.loan_status === "approved" && <Badge tone="amber">Promised to {b.lent_to}</Badge>}
                        {b.pending_requests > 0 && <Link to="/activity?tab=lending"><Badge tone="amber">{b.pending_requests} request(s)</Badge></Link>}
                      </div>
                      <div className="mt-auto flex gap-4 pt-3 text-sm font-medium">
                        <button className="text-accent" disabled={busyId === b.id} onClick={() => toggle(b)}>{b.is_public ? "Make private" : "Make public"}</button>
                        <button className="text-muted" onClick={() => setEditing(b)}>Edit</button>
                        {!out && <button className="ml-auto text-red-700" disabled={busyId === b.id} onClick={() => remove(b)}>Remove</button>}
                      </div>
                    </div>
                  </li>
                );
              })}
            </ul>
          </>
        )}
      </LoadState>
      {editing && <EditDialog book={editing} onClose={() => setEditing(null)} onSaved={() => { setEditing(null); books.reload(); }} />}
    </>
  );
}

function EditDialog({ book, onClose, onSaved }) {
  const [form, setForm] = useState({ title: book.title, author: book.author || "", description: book.description || "", image_url: book.image_url || "" });
  const [error, setError] = useState("");
  const { toast } = useUi();
  const bind = (key) => ({ value: form[key], onChange: (e) => setForm({ ...form, [key]: e.target.value }) });

  const save = async (e) => {
    e.preventDefault();
    setError("");
    try {
      await api.put(`/books/${book.id}`, form);
      toast("Saved");
      onSaved();
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  return (
    <Modal title="Edit book" onClose={onClose}>
      <form onSubmit={save} className="space-y-3">
        {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
        <input className="input" aria-label="Title" placeholder="Title" required maxLength={300} {...bind("title")} />
        <input className="input" aria-label="Author" placeholder="Author" maxLength={300} {...bind("author")} />
        <input className="input" aria-label="Cover image link" placeholder="Cover image link" type="url" {...bind("image_url")} />
        <textarea className="input" aria-label="Description" placeholder="Description" rows={4} maxLength={5000} {...bind("description")} />
        <div className="flex justify-end gap-2">
          <button type="button" className="btn-secondary" onClick={onClose}>Cancel</button>
          <button className="btn-primary">Save</button>
        </div>
      </form>
    </Modal>
  );
}
