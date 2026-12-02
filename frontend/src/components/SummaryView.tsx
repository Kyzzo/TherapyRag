// An AI overview or session summary: the warning label, each section's claims (with evidence), and the sources.
import type { Overview } from "../api";
import ClaimList from "./ClaimList";
import SourceList from "./SourceList";

export default function SummaryView({ summary, compact = false }: { summary: Overview; compact?: boolean }) {
  return (
    <div className={compact ? "text-xs" : "text-sm"}>
      <p className="mt-1 mb-2 text-xs font-semibold text-amber-800">⚠️ {summary.label}</p>
      {summary.stale && (
        <p className="mb-2 rounded bg-red-50 px-2 py-1 text-xs text-red-800">
          Records were added or removed after this was generated, so it may be out of date. Regenerate to update it.
        </p>
      )}
      {summary.sections.map((section) => (
        <div key={section.key} className="mb-2">
          <h3 className="font-semibold">{section.title}</h3>
          {section.claims.length > 0 ? (
            <ClaimList claims={section.claims} sources={summary.sources} compact={compact} />
          ) : (
            <p className="text-slate-500">Nothing in the records for this section.</p>
          )}
        </div>
      ))}
      {summary.generated_at && (
        <p className="mt-2 text-xs text-slate-500">
          Generated {new Date(summary.generated_at).toLocaleString()}
          {summary.model && ` · ${summary.model}`}
        </p>
      )}
      <SourceList sources={summary.sources} />
    </div>
  );
}
