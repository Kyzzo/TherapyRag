// AI claims, each with its [n] citations. Clicking a claim shows the exact words from the record that back it
// (the backend checked every quote is really in that source), so the therapist can verify without opening files.
import { openDocument, type Claim, type Source } from "../api";

export default function ClaimList({ claims, sources, compact = false }: { claims: Claim[]; sources: Source[]; compact?: boolean }) {
  const bySource = new Map(sources.map((s) => [s.number, s]));
  return (
    <ul className={`space-y-1 ${compact ? "text-xs" : "text-sm"}`}>
      {claims.map((claim, index) => (
        <li key={index}>
          <details className="group">
            <summary className="cursor-pointer list-none">
              <span className={claim.text.startsWith("Records disagree:") ? "font-medium text-red-800" : ""}>{claim.text}</span>
              {claim.sources.map((n) => (
                <span key={n} className="ml-0.5 text-blue-700">
                  [{n}]
                </span>
              ))}
              <span className="ml-1 text-xs text-slate-400 group-open:hidden">show evidence</span>
            </summary>
            <ul className="mt-1 mb-2 space-y-1 border-l-2 border-slate-300 pl-2 text-xs text-slate-600">
              {claim.evidence.map((evidence, i) => {
                const source = bySource.get(evidence.source);
                return (
                  <li key={i}>
                    “{evidence.quote}”{" "}
                    {source && (
                      <button className="text-blue-600 hover:underline" onClick={() => openDocument(source.document_id)}>
                        [{evidence.source}] {source.file_name}, {source.date}
                      </button>
                    )}
                  </li>
                );
              })}
            </ul>
          </details>
        </li>
      ))}
    </ul>
  );
}
