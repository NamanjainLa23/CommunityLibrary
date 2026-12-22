import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Badge, Empty, LoadState, PageHeader } from "../components/ui";
import { useApp } from "../context/app";
import { useUi } from "../context/ui";
import { useLoad } from "../hooks";
import api, { errorMessage } from "../services/api";

export default function CommunityDetail() {
  const { id } = useParams();
  const [busy, setBusy] = useState(false);
  const { toast, confirm } = useUi();
  const { me, refresh } = useApp();
  const navigate = useNavigate();

  const data = useLoad(async () => {
    const community = (await api.get(`/communities/${id}`)).data;
    const requests = community.can_manage ? (await api.get(`/communities/${id}/join-requests`)).data : [];
    return { community, requests };
  }, [id]);
  const community = data.data?.community;

  const run = async (action, success) => {
    setBusy(true);
    try {
      await action();
      toast(success);
    } catch (e) {
      toast(errorMessage(e), "error");
    } finally {
      await data.reload();
      refresh();
      setBusy(false);
    }
  };

  const decide = (r, status) =>
    run(() => api.patch(`/communities/${id}/join-requests/${r.id}`, { status }), status === "approved" ? `${r.name} is in` : "Request declined");

  const setRole = async (m, role) => {
    if (await confirm({ title: role === "admin" ? `Make ${m.username} an admin?` : `Remove admin role from ${m.username}?`, body: "Admins approve requests and manage members." })) {
      run(() => api.patch(`/communities/${id}/members/${m.id}`, { role }), "Role updated");
    }
  };

  const remove = async (m) => {
    if (await confirm({ title: `Remove ${m.username}?`, body: "Their books will no longer be shared here.", action: "Remove", danger: true })) {
      run(() => api.delete(`/communities/${id}/members/${m.id}`), "Member removed");
    }
  };

  const leave = async () => {
    const last = community.role === "admin" && community.member_count === 1;
    const ok = await confirm({
      title: `Leave ${community.name}?`,
      body: last ? "You're the only member, so this community will be deleted." : "You'll stop seeing each other's books.",
      action: "Leave", danger: true,
    });
    if (!ok) return;
    try {
      await api.post(`/communities/${id}/leave`);
      toast("You left the community");
      navigate("/communities");
    } catch (e) {
      toast(errorMessage(e), "error");
    }
  };

  return (
    <>
      <Link to="/communities" className="text-sm text-accent">← All communities</Link>
      <LoadState loading={data.loading} error={data.error} onRetry={data.reload}>
        {community && (
          <>
            <PageHeader title={community.name} subtitle={`${community.member_count} member${community.member_count === 1 ? "" : "s"}`}>
              <div className="flex gap-2">
                {community.role && <Link to={`/discover?community=${id}`} className="btn-primary">Browse books</Link>}
                {community.role && <button className="btn-danger" onClick={leave}>Leave</button>}
                {!community.role && !community.request_pending && <button className="btn-primary" disabled={busy} onClick={() => run(() => api.post(`/communities/${id}/join`), "Request sent")}>Ask to join</button>}
                {community.request_pending && <button className="btn-secondary" disabled={busy} onClick={() => run(() => api.delete(`/communities/${id}/join`), "Request withdrawn")}>Cancel request</button>}
              </div>
            </PageHeader>

            {community.can_manage && (
              <section className="mb-7">
                <h2 className="mb-2 font-serif text-xl">Join requests</h2>
                {data.data.requests.length === 0 && <p className="text-sm text-muted">No one is waiting.</p>}
                <ul className="space-y-2">
                  {data.data.requests.map((r) => (
                    <li key={r.id} className="card flex flex-wrap items-center gap-3 p-4">
                      <p className="min-w-0 flex-1"><b>{r.name}</b> <span className="text-sm text-muted">@{r.username}</span></p>
                      <button className="btn-primary" disabled={busy} onClick={() => decide(r, "approved")}>Accept</button>
                      <button className="btn-secondary" disabled={busy} onClick={() => decide(r, "rejected")}>Decline</button>
                    </li>
                  ))}
                </ul>
              </section>
            )}

            {community.members.length > 0 ? (
              <section>
                <h2 className="mb-2 font-serif text-xl">Members</h2>
                <ul className="card divide-y divide-line">
                  {community.members.map((m) => (
                    <li key={m.id} className="flex flex-wrap items-center gap-3 p-3">
                      <div className="min-w-0 flex-1">
                        <p className="truncate font-medium">{[m.first_name, m.last_name].filter(Boolean).join(" ") || m.username}</p>
                        <p className="truncate text-sm text-muted">@{m.username}</p>
                      </div>
                      {m.role === "admin" && <Badge tone="blue">Admin</Badge>}
                      {m.id !== me?.id && community.role && <Link className="text-sm text-accent" to={`/discover?owner=${m.id}`}>Shelf</Link>}
                      {community.can_manage && m.id !== me?.id && (
                        m.role === "admin" ? (
                          <button className="text-sm text-muted" disabled={busy} onClick={() => setRole(m, "member")}>Remove admin</button>
                        ) : (
                          <>
                            <button className="text-sm text-muted" disabled={busy} onClick={() => setRole(m, "admin")}>Make admin</button>
                            <button className="text-sm text-red-700" disabled={busy} onClick={() => remove(m)}>Remove</button>
                          </>
                        )
                      )}
                    </li>
                  ))}
                </ul>
              </section>
            ) : (
              <Empty title="Members only">Join to see who's here and what they're lending.</Empty>
            )}
          </>
        )}
      </LoadState>
    </>
  );
}
