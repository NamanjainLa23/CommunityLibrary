import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Badge, Cover, Empty, LoadState, PageHeader, Tabs } from "../components/ui";
import { useApp } from "../context/app";
import { useUi } from "../context/ui";
import { useLoad } from "../hooks";
import api, { errorMessage } from "../services/api";

const STATUS = {
  pending: ["amber", "Waiting for approval"],
  approved: ["blue", "Approved, awaiting handover"],
  completed: ["green", "On loan"],
  return_requested: ["amber", "Return requested"],
  returned: ["gray", "Returned"],
  received: ["gray", "Returned"], // legacy value
  rejected: ["red", "Declined"],
  cancelled: ["gray", "Cancelled"],
};

// Buttons per side and status. `ask` adds a confirmation step.
const ACTIONS = {
  lending: {
    pending: [
      { to: "approved", label: "Approve" },
      { to: "rejected", label: "Decline", quiet: true, ask: "Decline this request?" },
    ],
    approved: [
      { to: "completed", label: "Mark as given", ask: "Have you handed the book over?" },
      { to: "rejected", label: "Decline", quiet: true, ask: "Withdraw your approval?" },
    ],
    completed: [{ to: "returned", label: "Mark returned", quiet: true, ask: "Do you have the book back?" }],
    return_requested: [{ to: "returned", label: "Confirm returned", ask: "Do you have the book back?" }],
  },
  borrowing: {
    pending: [{ to: "cancelled", label: "Cancel request", quiet: true, ask: "Cancel your request?" }],
    approved: [{ to: "cancelled", label: "Cancel request", quiet: true, ask: "Cancel your request?" }],
    completed: [{ to: "return_requested", label: "Return this book", ask: "Tell the owner you're ready to return it?" }],
    return_requested: [{ to: "completed", label: "Keep it longer", quiet: true, ask: "Withdraw your return request?" }],
  },
};

const GROUPS = {
  lending: [
    ["Needs your action", ["return_requested", "pending"]],
    ["Waiting for handover", ["approved"]],
    ["Currently lent out", ["completed"]],
  ],
  borrowing: [
    ["With you", ["completed", "return_requested"]],
    ["Requests", ["approved", "pending"]],
  ],
};
const HISTORY = ["returned", "received", "rejected", "cancelled"];

export default function Activity() {
  const [params, setParams] = useSearchParams();
  const tab = params.get("tab") === "borrowing" ? "borrowing" : "lending";
  const [busyId, setBusyId] = useState(null);
  const { toast, confirm } = useUi();
  const { counts, refresh } = useApp();

  const data = useLoad(async () => {
    const [lending, borrowing] = await Promise.all([api.get("/borrow_requests/received"), api.get("/borrow_requests/me")]);
    return { lending: lending.data, borrowing: borrowing.data };
  });
  const items = data.data?.[tab] || [];

  const act = async (request, action) => {
    if (action.ask && !(await confirm({ title: action.ask, body: request.book_title, action: action.label }))) return;
    setBusyId(request.id);
    try {
      await api.patch(`/borrow_requests/${request.id}/status`, { status: action.to });
      toast("Updated");
    } catch (e) {
      toast(errorMessage(e), "error");
    } finally {
      await data.reload();
      refresh();
      setBusyId(null);
    }
  };

  const card = (r) => {
    const person = tab === "lending" ? r.requester_name : r.owner_name;
    const [tone, label] = STATUS[r.status] || ["gray", r.status];
    return (
      <li key={r.id} className="card flex gap-3 p-3">
        <Cover src={r.book_image_url} title={r.book_title} />
        <div className="min-w-0 flex-1">
          <p className="line-clamp-2 font-serif text-lg leading-snug">{r.book_title}</p>
          <p className="text-sm text-muted">{tab === "lending" ? "Borrower" : "Owner"}: {person}</p>
          <p className="mt-1"><Badge tone={tone}>{label}</Badge></p>
          {r.message && <p className="mt-1 break-words text-sm italic text-muted">“{r.message}”</p>}
          {r.contact_mobile && (
            <p className="mt-1 text-sm">Contact {person}: <a className="text-accent underline" href={`tel:${r.contact_mobile}`}>{r.contact_mobile}</a></p>
          )}
          <div className="mt-2 flex flex-wrap gap-2">
            {(ACTIONS[tab][r.status] || []).map((a) => (
              <button key={a.to} className={a.quiet ? "btn-secondary" : "btn-primary"} disabled={busyId === r.id} onClick={() => act(r, a)}>
                {a.label}
              </button>
            ))}
          </div>
        </div>
      </li>
    );
  };

  const history = items.filter((r) => HISTORY.includes(r.status));

  return (
    <>
      <PageHeader title="Loans" subtitle="Requests, handovers and returns." />
      <Tabs value={tab} onChange={(t) => setParams({ tab: t }, { replace: true })} tabs={[
        { key: "lending", label: "Lending", count: counts.lending },
        { key: "borrowing", label: "Borrowing" },
      ]} />
      <LoadState loading={data.loading} error={data.error} onRetry={data.reload}>
        {items.length === 0 ? (
          <Empty title={tab === "lending" ? "No one has asked yet" : "You haven't borrowed anything yet"}>
            {tab === "lending" ? "Requests for your books appear here." : "Find something on the Discover page."}
          </Empty>
        ) : (
          <div className="space-y-7">
            {GROUPS[tab].map(([title, statuses]) => {
              const group = items.filter((r) => statuses.includes(r.status));
              if (!group.length) return null;
              return (
                <section key={title}>
                  <h2 className="mb-2 font-serif text-xl">{title}</h2>
                  <ul className="grid gap-3 lg:grid-cols-2">{group.map(card)}</ul>
                </section>
              );
            })}
            {history.length > 0 && (
              <details>
                <summary className="cursor-pointer font-serif text-xl">History ({history.length})</summary>
                <ul className="mt-2 grid gap-3 lg:grid-cols-2">{history.map(card)}</ul>
              </details>
            )}
          </div>
        )}
      </LoadState>
    </>
  );
}
