import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Badge, Count, Empty, LoadState, PageHeader } from "../components/ui";
import { useUi } from "../context/ui";
import { useLoad } from "../hooks";
import api, { errorMessage } from "../services/api";

export default function Communities() {
  const [name, setName] = useState("");
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const { toast } = useUi();
  const navigate = useNavigate();
  const list = useLoad(async () => (await api.get("/communities")).data);
  const all = list.data || [];
  const mine = all.filter((c) => c.role);
  const manageOnly = all.filter((c) => !c.role && c.can_manage && c.pending_count > 0);
  const others = all.filter((c) => !c.role && c.name.toLowerCase().includes(text.trim().toLowerCase()));

  const run = async (action, success) => {
    setBusy(true);
    try {
      await action();
      toast(success);
    } catch (e) {
      toast(errorMessage(e), "error");
    } finally {
      await list.reload();
      setBusy(false);
    }
  };

  const create = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await api.post("/communities", { name });
      toast("Community created. You're its admin.");
      navigate(`/communities/${res.data.id}`);
    } catch (err) {
      toast(errorMessage(err), "error");
      setBusy(false);
    }
  };

  const row = (c, action) => (
    <li key={c.id} className="card flex items-center gap-3 p-4">
      <div className="min-w-0 flex-1">
        <Link to={`/communities/${c.id}`} className="block truncate font-serif text-lg hover:text-accent">{c.name}</Link>
        <p className="text-sm text-muted">{c.member_count} member{c.member_count === 1 ? "" : "s"}</p>
      </div>
      {c.role === "admin" && <Badge tone="blue">Admin</Badge>}
      {c.pending_count > 0 && <Count n={c.pending_count} />}
      {action}
    </li>
  );

  return (
    <>
      <PageHeader title="Communities" subtitle="Books are shared within the groups you belong to." />
      <form onSubmit={create} className="card mb-6 flex flex-col gap-2 p-4 sm:flex-row">
        <input className="input" aria-label="New community name" placeholder="Start a new community, e.g. Maple Court" minLength={3} maxLength={80} required value={name} onChange={(e) => setName(e.target.value)} />
        <button className="btn-primary shrink-0" disabled={busy}>Create community</button>
      </form>

      <LoadState loading={list.loading} error={list.error} onRetry={list.reload}>
        <div className="grid gap-8 lg:grid-cols-2">
          <section>
            <h2 className="mb-2 font-serif text-xl">Yours</h2>
            {mine.length === 0 && <Empty title="None yet">Ask to join one, or create your own.</Empty>}
            <ul className="space-y-2">{mine.map((c) => row(c, <Link to={`/communities/${c.id}`} className="btn-secondary">Open</Link>))}</ul>
            {manageOnly.length > 0 && (
              <>
                <h2 className="mb-2 mt-6 font-serif text-xl">Needs a site admin</h2>
                <ul className="space-y-2">{manageOnly.map((c) => row(c, <Link to={`/communities/${c.id}`} className="btn-secondary">Review</Link>))}</ul>
              </>
            )}
          </section>
          <section>
            <h2 className="mb-2 font-serif text-xl">Find more</h2>
            <input type="search" className="input mb-2" aria-label="Search communities" placeholder="Search communities" value={text} onChange={(e) => setText(e.target.value)} />
            {others.length === 0 && <Empty title="No other communities" />}
            <ul className="space-y-2">
              {others.map((c) => row(c, c.request_pending ? (
                <button className="btn-secondary" disabled={busy} onClick={() => run(() => api.delete(`/communities/${c.id}/join`), "Request withdrawn")}>Cancel request</button>
              ) : (
                <button className="btn-primary" disabled={busy} onClick={() => run(() => api.post(`/communities/${c.id}/join`), "Request sent to the admins")}>Ask to join</button>
              )))}
            </ul>
          </section>
        </div>
      </LoadState>
    </>
  );
}
