// Shows the citations under an AI answer. [1] in the answer = source #1 here.
import { openDocument, type Source } from "../api";

export default function SourceList({ sources }: { sources: Source[] }) {
  if (sources.length === 0) return null;

  return (
    <details className="mt-2 text-xs">
      <summary className="cursor-pointer text-slate-500">Sources ({sources.length})</summary>
      <ol className="mt-1 space-y-1">
        {sources.map((source) => (
          <li key={source.number}>
            <button className="text-left text-blue-600 hover:underline" onClick={() => openDocument(source.document_id)}>
              [{source.number}] {source.file_name}, {source.date}
            </button>
            <p className="text-slate-500">“{source.preview}…”</p>
          </li>
        ))}
      </ol>
    </details>
  );
}
