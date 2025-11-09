import { Citation } from "../../lib/types";

export default function CitationPanel({ citations }: { citations: Citation[] }) {
  if (!citations?.length) {
    return <div className="text-neutral-400">No citations yet.</div>;
  }
  return (
    <div className="space-y-2">
      <h4 className="font-medium text-neutral-100">Citations</h4>
      <ul className="space-y-1 text-sm">
        {citations.map((c, i) => (
          <li key={i} className="rounded border border-neutral-800 bg-neutral-950 px-2 py-1 text-neutral-100">
            {c.title} {c.chunkId ? ` - ${c.chunkId}` : ""}
          </li>
        ))}
      </ul>
    </div>
  );
}
