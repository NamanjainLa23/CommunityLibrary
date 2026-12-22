import { Link } from "react-router-dom";
import { Empty, LoadState, PageHeader } from "../components/ui";
import { useApp } from "../context/app";
import { useUi } from "../context/ui";
import { useLoad } from "../hooks";
import api, { errorMessage } from "../services/api";

export default function Notifications() {
  const { refresh } = useApp();
  const { toast } = useUi();
  const list = useLoad(async () => (await api.get("/notifications")).data);
  const items = list.data || [];

  const readAll = async () => {
    try {
      await api.post("/notifications/read-all");
      await list.reload();
      refresh();
    } catch (e) {
      toast(errorMessage(e), "error");
    }
  };

    const markRead = async (n) => {
    if (n.is_read) return;
    try {
      await api.post(`/notifications/${n.id}/read`);
      await list.reload();
      refresh();
    } catch { /* stays unread; "Mark all read" still works */ }
  };

  return (
    <div className="max-w-2xl">
      <PageHeader title="Notifications">
        {items.some((n) => !n.is_read) && <button className="btn-secondary" onClick={readAll}>Mark all read</button>}
      </PageHeader>
      <LoadState loading={list.loading} error={list.error} onRetry={list.reload}>
        {items.length === 0 && <Empty title="You're all caught up" />}
        <ul className="space-y-2">
          {items.map((n) => (
            <li key={n.id}>
              <Link to={n.link || "/notifications"} onClick={() => markRead(n)} className={`card block p-4 hover:border-accent ${n.is_read ? "opacity-70" : "border-l-4 border-l-accent"}`}>
                <p className="font-medium">{n.title}{!n.is_read && <span className="sr-only"> (unread)</span>}</p>
                <p className="break-words text-sm text-muted">{n.body}</p>
                <p className="mt-1 text-xs text-muted">{new Date(n.created_at).toLocaleString()}</p>
              </Link>
            </li>
          ))}
        </ul>
      </LoadState>
    </div>
  );
}
