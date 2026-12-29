/** A short patron-facing alert. Raw tool text stays in the Debug panel. */

export default function ReadError({ title, hint }: { title: string; hint?: string }) {
  return (
    <div role="alert" className="card grid gap-1 border-[var(--hd-roof)] p-3 text-sm">
      <p className="font-semibold break-words">{title}</p>
      {hint && <p className="muted break-words">{hint}</p>}
    </div>
  );
}
