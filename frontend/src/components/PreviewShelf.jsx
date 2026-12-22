import { useLoad } from "../hooks";
import api from "../services/api";
import { Cover } from "./ui";

export default function PreviewShelf({ communityId }) {
  const { data, loading, error } = useLoad(
    async () => (await api.get(`/communities/${communityId}/preview`)).data,
    [communityId],
  );

  if (loading) return <div className="h-44 animate-pulse rounded-2xl bg-line/50" />;
  if (error) return <p className="text-sm text-muted">Couldn't load the preview.</p>;
  if (!data.total) return <p className="text-sm text-muted">No books yet. Join and be the first to share one.</p>;

  return (
    <div>
      <p className="mb-2 text-sm text-muted">{data.total} book{data.total === 1 ? "" : "s"} on this shelf. Join to borrow.</p>
      <ul className="flex gap-4 overflow-x-auto border-b-8 border-amber-800 px-2 pt-2">
        {data.books.map((b) => (
          <li key={b.id} className="w-24 shrink-0 pb-2" title={b.author || ""}>
            <Cover src={b.image_url} title={b.title} className="h-36 w-24" />
            <p className="mt-1 truncate text-xs">{b.title}</p>
          </li>
        ))}
      </ul>
    </div>
  );
}