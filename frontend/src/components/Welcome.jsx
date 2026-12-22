import { Link } from "react-router-dom";
import { useUi } from "../context/ui";
import { useLoad } from "../hooks";
import api, { errorMessage } from "../services/api";
import PreviewShelf from "./PreviewShelf";
import { LoadState } from "./ui";

export default function Welcome() {
  const { toast } = useUi();
  const list = useLoad(async () => (await api.get("/communities")).data);

  const join = async (c) => {
    try {
      await api.post(`/communities/${c.id}/join`);
      toast("Request sent to the admin");
    } catch (e) {
      toast(errorMessage(e), "error");
    }
    list.reload();
  };

  return (
    <LoadState loading={list.loading} error={list.error} onRetry={list.reload}>
      <p className="mb-4 font-serif text-xl">
        Pick a club to start borrowing. While you wait, <Link to="/add" className="text-accent underline">add your first book</Link>.
      </p>
      <div className="space-y-4">
        {(list.data || []).map((c) => (
          <section key={c.id} className="card p-4">
            <div className="mb-2 flex items-center justify-between gap-3">
              <h2 className="font-serif text-xl">{c.name}</h2>
              <button className="btn-primary" disabled={c.request_pending} onClick={() => join(c)}>
                {c.request_pending ? "Waiting for approval" : "Ask to join"}
              </button>
            </div>
            <PreviewShelf communityId={c.id} />
          </section>
        ))}
      </div>
    </LoadState>
  );
}