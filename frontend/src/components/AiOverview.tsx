// The AI-generated patient overview. Always shows the warning label.
// Shows the last saved overview right away; "Regenerate" makes a new one (an AI call) and saves it.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { generateOverview, getSavedOverview } from "../api";
import SourceList from "./SourceList";

export default function AiOverview({ patientId }: { patientId: number }) {
  const queryClient = useQueryClient();
  const saved = useQuery({ queryKey: ["overview", patientId], queryFn: () => getSavedOverview(patientId) });
  const generate = useMutation({
    mutationFn: () => generateOverview(patientId),
    onSuccess: (overview) => queryClient.setQueryData(["overview", patientId], overview),
  });
  const overview = saved.data;

  return (
    <section className="rounded-lg border-2 border-amber-300 bg-amber-50 p-4">
      <div className="mb-2 flex items-center justify-between">
        <h2 className="font-semibold">AI Overview</h2>
        <button
          className="rounded bg-amber-600 px-3 py-1 text-sm text-white disabled:opacity-50"
          disabled={generate.isPending || saved.isLoading}
          onClick={() => generate.mutate()}
        >
          {generate.isPending ? "Generating…" : overview ? "Regenerate" : "Generate"}
        </button>
      </div>

      {(saved.error || generate.error) && (
        <p className="text-sm text-red-600">{(generate.error ?? saved.error)?.message}</p>
      )}

      {overview && (
        <>
          <p className="mb-2 text-xs font-semibold text-amber-800">⚠️ {overview.label}</p>
          <div className="whitespace-pre-wrap text-sm">{overview.summary}</div>
          {overview.generated_at && (
            <p className="mt-2 text-xs text-slate-500">Generated {new Date(overview.generated_at).toLocaleString()}</p>
          )}
          <SourceList sources={overview.sources} />
        </>
      )}
    </section>
  );
}
