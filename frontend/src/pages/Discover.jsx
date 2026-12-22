import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Badge, Cover, Empty, LoadState, Modal, PageHeader } from "../components/ui";
import { useApp } from "../context/app";
import { useUi } from "../context/ui";
import { useLoad } from "../hooks";
import api, { errorMessage } from "../services/api";

export default function Discover() {
  const [params, setParams] = useSearchParams();
  const community = params.get("community") || "";
  const owner = params.get("owner") || "";
  const [text, setText] = useState(params.get("q") || "");
  const [query, setQuery] = useState(text);
  const [availableOnly, setAvailableOnly] = useState(false);
  const [asking, setAsking] = useState(null);
  const { refresh } = useApp();

  useEffect(() => {
    const timer = setTimeout(() => setQuery(text.trim()), 300);
    return () => clearTimeout(timer);
  }, [text]);

  const communities = useLoad(async () => (await api.get("/communities/me")).data);
  const books = useLoad(async () => (await api.get("/books/discover", {
    params: { query: query || undefined, community_id: community || undefined, owner_id: owner || undefined },
  })).data, [query, community, owner]);

  const setParam = (key, value) => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value); else next.delete(key);
    setParams(next, { replace: true });
  };

  const shown = (books.data || []).filter((b) => !availableOnly || b.available);
  const noCommunity = communities.data && communities.data.length === 0;

  return (
    <>
      <PageHeader title="Discover" subtitle="Books your neighbours are happy to lend." />

      {noCommunity ? (
        <Empty title="Join a community to see books">
          <p>Books are shared between members of the same community.</p>
          <Link to="/communities" className="btn-primary mt-4">Find or create a community</Link>
        </Empty>
      ) : (
        <>
          <input type="search" className="input" placeholder="Search title, author, ISBN or neighbour" aria-label="Search books" value={text} onChange={(e) => setText(e.target.value)} />
          <div className="my-3 flex flex-wrap items-center gap-2">
            <select aria-label="Community" className="input w-auto py-2 text-sm" value={community} onChange={(e) => setParam("community", e.target.value)}>
              <option value="">All my communities</option>
              {(communities.data || []).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
            <label className="flex items-center gap-2 text-sm text-muted">
              <input type="checkbox" className="h-4 w-4 accent-accent" checked={availableOnly} onChange={(e) => setAvailableOnly(e.target.checked)} />
              Available now
            </label>
            {owner && <button className="btn-secondary" onClick={() => setParam("owner", "")}>Showing one shelf ✕</button>}
          </div>

          <LoadState loading={books.loading} error={books.error} onRetry={books.reload}>
            {shown.length === 0 ? (
              <Empty title={query || availableOnly || owner ? "No books match" : "No books shared yet"}>
                {query || availableOnly || owner ? "Try a different search or filter." : <>Be the first: <Link to="/add" className="text-accent underline">add a book</Link>.</>}
              </Empty>
            ) : (
              <ul className="grid gap-3 sm:grid-cols-2">
                {shown.map((b) => (
                  <li key={b.id} className="card flex gap-3 p-3">
                    <Cover src={b.image_url} title={b.title} className="h-32 w-22" />
                    <div className="flex min-w-0 flex-1 flex-col">
                      <p className="line-clamp-2 font-serif text-lg leading-snug">{b.title}</p>
                      <p className="truncate text-sm text-muted">{b.author}</p>
                      <button className="mt-1 self-start truncate text-xs text-accent underline" onClick={() => setParam("owner", b.owner_id)}>
                        {b.owner_name}'s shelf
                      </button>
                      <div className="mt-auto flex items-center justify-end gap-2 pt-2">
                        {b.my_request_status === "pending" && <Badge tone="amber">Requested</Badge>}
                        {b.my_request_status === "approved" && <Badge tone="blue">Approved for you</Badge>}
                        {["completed", "return_requested"].includes(b.my_request_status) && <Badge tone="green">With you</Badge>}
                        {!b.my_request_status && !b.available && <Badge>On loan</Badge>}
                        {!b.my_request_status && b.available && <button className="btn-primary" onClick={() => setAsking(b)}>Borrow</button>}
                        {b.my_request_status && <Link to="/activity?tab=borrowing" className="text-xs text-accent underline">View</Link>}
                      </div>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </LoadState>
        </>
      )}
      {asking && <BorrowDialog book={asking} onClose={() => setAsking(null)} onDone={() => { setAsking(null); books.reload(); refresh(); }} />}
    </>
  );
}

function BorrowDialog({ book, onClose, onDone }) {
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const { toast } = useUi();

  const send = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      await api.post("/borrow_requests/", { book_id: book.id, message });
      toast(`Request sent to ${book.owner_name}`);
      onDone();
    } catch (err) {
      toast(errorMessage(err, "Couldn't send the request"), "error");
      onDone(); // the book's state has probably changed
    }
  };

  return (
    <Modal title={`Borrow “${book.title}”`} onClose={onClose}>
      <form onSubmit={send}>
        <label className="text-sm text-muted">
          Message to {book.owner_name} (optional)
          <textarea className="input mt-1 text-ink" rows={3} maxLength={500} value={message} onChange={(e) => setMessage(e.target.value)} placeholder="When could I pick it up?" />
        </label>
        <div className="mt-4 flex justify-end gap-2">
          <button type="button" className="btn-secondary" onClick={onClose}>Cancel</button>
          <button className="btn-primary" disabled={busy}>{busy ? "Sending…" : "Send request"}</button>
        </div>
      </form>
    </Modal>
  );
}
