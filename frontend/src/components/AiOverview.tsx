// The AI-generated patient overview. Always shows the warning label.
import { useMutation } from "@tanstack/react-query";
import { generateOverview } from "../api";
import SourceList from "./SourceList";

export default function AiOverview({ patientId }: { patientId: number }) {
  const overview = useMutation({ mutationFn: () => generateOverview(patientId) });

  return (
    <section className="rounded-lg border-2 border-amber-300 bg-amber-50 p-4">
      <div className="mb-2 flex items-center justify-between">
        <h2 className="font-semibold">AI Overview</h2>
        <button
          className="rounded bg-amber-600 px-3 py-1 text-sm text-white disabled:opacity-50"
          disabled={overview.isPending}
          onClick={() => overview.mutate()}
        >
          {overview.isPending ? "Generating…" : overview.data ? "Regenerate" : "Generate"}
        </button>
      </div>

      {overview.error && <p className="text-sm text-red-600">{overview.error.message}</p>}

      {overview.data && (
        <>
          <p className="mb-2 text-xs font-semibold text-amber-800">⚠️ {overview.data.label}</p>
          <div className="whitespace-pre-wrap text-sm">{overview.data.summary}</div>
          <SourceList sources={overview.data.sources} />
        </>
      )}
    </section>
  );
}
