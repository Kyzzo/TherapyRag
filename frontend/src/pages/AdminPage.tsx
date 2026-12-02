// Admin-only page: invite therapists (sign-up is invitation-only), manage therapists (role, deactivation),
// see every patient and who can open them, read the audit log, and choose which AI model the practice uses.
// The backend checks admin rights on every call.
import { useEffect, useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import {
  createInvitation,
  deletePatient,
  endAccess,
  getAdminPatients,
  getAdminTherapists,
  getAuditLog,
  grantAccess,
  updateTherapist,
  type AccessLevel,
  getAISettings,
  getInvitations,
  getMe,
  revokeInvitation,
  saveAISettings,
  testAISettings,
  type AISettings,
  type AISettingsInput,
  type Invitation,
} from "../api";

const card = "rounded-lg bg-white p-5 shadow";
const input = "w-full rounded border border-slate-300 px-3 py-2 text-sm";
const label = "mb-1 block text-xs font-semibold text-slate-600";
const button = "rounded bg-blue-600 px-4 py-2 text-sm font-medium text-white disabled:opacity-50";

export default function AdminPage() {
  const me = useQuery({ queryKey: ["me"], queryFn: getMe });

  if (me.isLoading) return <p className="p-8">Loading…</p>;
  if (me.data?.role !== "admin") {
    return (
      <main className="mx-auto max-w-3xl p-8">
        <p className="text-slate-700">This page is for practice admins.</p>
        <Link to="/" className="text-sm text-blue-600 hover:underline">← Back to patients</Link>
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-4xl space-y-6 p-8">
      <header>
        <Link to="/" className="text-sm text-blue-600 hover:underline">← Back to patients</Link>
        <h1 className="mt-2 text-2xl font-bold text-slate-800">Admin</h1>
      </header>
      <InvitationsSection />
      <TherapistsSection myId={me.data.therapist_id} />
      <PatientsSection />
      <AuditLogSection />
      <AISettingsSection />
    </main>
  );
}

// ---------- Invitations ----------

function invitationStatus(invitation: Invitation) {
  if (invitation.accepted_at) return { text: "Accepted", style: "bg-green-100 text-green-800" };
  if (invitation.revoked_at) return { text: "Revoked", style: "bg-slate-100 text-slate-500" };
  return { text: "Pending", style: "bg-amber-100 text-amber-800" };
}

function InvitationsSection() {
  const queryClient = useQueryClient();
  const invitations = useQuery({ queryKey: ["invitations"], queryFn: getInvitations });
  const [email, setEmail] = useState("");
  const [role, setRole] = useState("therapist");

  const refresh = () => queryClient.invalidateQueries({ queryKey: ["invitations"] });
  const invite = useMutation({
    mutationFn: () => createInvitation(email, role),
    onSuccess: () => {
      setEmail("");
      setRole("therapist");
      refresh();
    },
  });
  const revoke = useMutation({ mutationFn: revokeInvitation, onSuccess: refresh });

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (email.trim()) invite.mutate();
  }

  return (
    <section className={card}>
      <h2 className="text-lg font-semibold">Invite a therapist</h2>
      <p className="mb-4 text-sm text-slate-500">
        Sign-up is invitation-only. After you invite someone, tell them to sign up with that exact email. Nobody is
        emailed automatically.
      </p>
      <form onSubmit={handleSubmit} className="flex flex-wrap items-end gap-3">
        <div className="min-w-64 flex-1">
          <label className={label} htmlFor="invite-email">Email</label>
          <input id="invite-email" type="email" className={input} value={email} onChange={(e) => setEmail(e.target.value)} placeholder="therapist@practice.com" />
        </div>
        <div>
          <label className={label} htmlFor="invite-role">Role</label>
          <select id="invite-role" className={input} value={role} onChange={(e) => setRole(e.target.value)}>
            <option value="therapist">Therapist</option>
            <option value="admin">Admin</option>
          </select>
        </div>
        <button className={button} disabled={invite.isPending || !email.trim()}>
          {invite.isPending ? "Inviting…" : "Invite"}
        </button>
      </form>
      {invite.error && <p className="mt-2 text-sm text-red-600">{invite.error.message}</p>}

      <ul className="mt-5 divide-y">
        {invitations.data?.length === 0 && <li className="py-2 text-sm text-slate-500">No invitations yet.</li>}
        {invitations.data?.map((invitation) => {
          const status = invitationStatus(invitation);
          return (
            <li key={invitation.invitation_id} className="flex items-center justify-between py-2 text-sm">
              <span>
                {invitation.email} <span className="text-slate-400">· {invitation.role}</span>
              </span>
              <span className="flex items-center gap-3">
                <span className={`rounded px-2 py-0.5 text-xs ${status.style}`}>{status.text}</span>
                {status.text === "Pending" && (
                  <button
                    className="text-xs text-red-600 hover:underline disabled:opacity-50"
                    disabled={revoke.isPending}
                    onClick={() => revoke.mutate(invitation.invitation_id)}
                  >
                    Revoke
                  </button>
                )}
              </span>
            </li>
          );
        })}
      </ul>
      {revoke.error && <p className="mt-2 text-sm text-red-600">{revoke.error.message}</p>}
    </section>
  );
}

// ---------- Therapists ----------

function TherapistsSection({ myId }: { myId: number }) {
  const queryClient = useQueryClient();
  const therapists = useQuery({ queryKey: ["admin-therapists"], queryFn: getAdminTherapists });
  const update = useMutation({
    mutationFn: ({ id, changes }: { id: number; changes: { role?: string; active?: boolean } }) => updateTherapist(id, changes),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin-therapists"] });
      queryClient.invalidateQueries({ queryKey: ["admin-patients"] });
    },
  });

  return (
    <section className={card}>
      <h2 className="text-lg font-semibold">Therapists</h2>
      <p className="mb-3 text-sm text-slate-500">
        Deactivate someone who leaves: they can no longer use the app. Then move their patients to someone else under
        Patients below. Reactivating restores their access.
      </p>
      <ul className="divide-y">
        {therapists.data?.map((t) => {
          const me = t.therapist_id === myId;
          return (
            <li key={t.therapist_id} className={`flex flex-wrap items-center justify-between gap-2 py-2 text-sm ${t.active ? "" : "opacity-60"}`}>
              <span>
                {t.name} <span className="text-slate-400">· {t.email}</span>
                {me && <span className="ml-1 text-xs text-slate-500">(you)</span>}
                <span className="block text-xs text-slate-500">
                  {t.patient_count} patient{t.patient_count === 1 ? "" : "s"} ·{" "}
                  <span className={t.signed_in ? "text-green-700" : ""}>{t.signed_in ? "has signed in" : "never signed in"}</span>
                  {!t.active && <span className="ml-1 font-medium text-red-700">· deactivated</span>}
                </span>
              </span>
              <span className="flex items-center gap-3 text-xs">
                <select
                  aria-label={`Role of ${t.name}`}
                  className="rounded border px-2 py-1"
                  value={t.role}
                  disabled={me || update.isPending}
                  title={me ? "You can't change your own role" : undefined}
                  onChange={(e) => update.mutate({ id: t.therapist_id, changes: { role: e.target.value } })}
                >
                  <option value="therapist">Therapist</option>
                  <option value="admin">Admin</option>
                </select>
                {!me && (
                  <button
                    className={`hover:underline disabled:opacity-50 ${t.active ? "text-red-600" : "text-blue-600"}`}
                    disabled={update.isPending}
                    onClick={() => {
                      const ok = t.active
                        ? window.confirm(`Deactivate ${t.name}? They won't be able to use the app.`)
                        : true;
                      if (ok) update.mutate({ id: t.therapist_id, changes: { active: !t.active } });
                    }}
                  >
                    {t.active ? "Deactivate" : "Reactivate"}
                  </button>
                )}
              </span>
            </li>
          );
        })}
      </ul>
      {update.error && <p className="mt-2 text-sm text-red-600">{update.error.message}</p>}
    </section>
  );
}

// ---------- Patients and who can open them ----------

function PatientsSection() {
  const queryClient = useQueryClient();
  const patients = useQuery({ queryKey: ["admin-patients"], queryFn: getAdminPatients });
  const [search, setSearch] = useState("");
  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ["admin-patients"] });
    queryClient.invalidateQueries({ queryKey: ["admin-therapists"] });
    queryClient.invalidateQueries({ queryKey: ["patients"] });
  };
  const end = useMutation({ mutationFn: endAccess, onSuccess: refresh });
  const remove = useMutation({ mutationFn: deletePatient, onSuccess: refresh });
  const shown = patients.data?.filter((p) => p.name.toLowerCase().includes(search.trim().toLowerCase())) ?? [];

  return (
    <section className={card}>
      <h2 className="text-lg font-semibold">Patients</h2>
      <p className="mb-3 text-sm text-slate-500">
        Every patient in the practice and who can open them. Add a co-therapist, a supervisor (read-only), or a
        replacement for someone who left; end access that's no longer needed.
      </p>
      <input type="search" aria-label="Search patients" className={`${input} mb-3`} placeholder="Search patients…" value={search} onChange={(e) => setSearch(e.target.value)} />
      {patients.error && <p className="text-sm text-red-600">{patients.error.message}</p>}
      <ul className="divide-y">
        {shown.map((p) => {
          const nobodyActive = !p.care_team.some((a) => a.therapist_active);
          return (
            <li key={p.patient_id} className="py-3 text-sm">
              <div className="flex items-center justify-between">
                <span className="font-medium">
                  {p.name} <span className="font-normal text-slate-400">· #{p.patient_id} · {p.status.toLowerCase()}</span>
                </span>
                <button
                  className="text-xs text-red-600 hover:underline disabled:opacity-50"
                  disabled={remove.isPending}
                  onClick={() =>
                    window.confirm(`Permanently delete ${p.name} (ID ${p.patient_id})? This deletes their records, documents, notes, and chats for every therapist. This cannot be undone.`) &&
                    remove.mutate(p.patient_id)
                  }
                >
                  Delete patient
                </button>
              </div>
              {nobodyActive && <p className="text-xs font-medium text-red-700">No active therapist can open this patient. Add one below.</p>}
              <ul className="mt-1 space-y-0.5 text-xs">
                {p.care_team.map((a) => (
                  <li key={a.access_id} className="flex items-center gap-2">
                    <span className={a.therapist_active ? "" : "text-slate-400 line-through"}>
                      {a.name} ({a.email})
                    </span>
                    <span className="rounded bg-slate-100 px-1.5">{a.access_level === "read_only" ? "read-only" : "full"}</span>
                    <button
                      className="text-red-600 hover:underline disabled:opacity-50"
                      disabled={end.isPending}
                      onClick={() => window.confirm(`End ${a.name}'s access to ${p.name}?`) && end.mutate(a.access_id)}
                    >
                      End access
                    </button>
                  </li>
                ))}
              </ul>
              <GrantAccessForm patientId={p.patient_id} onDone={refresh} />
            </li>
          );
        })}
      </ul>
      {(end.error || remove.error) && <p className="mt-2 text-sm text-red-600">{(end.error ?? remove.error)?.message}</p>}
    </section>
  );
}

function GrantAccessForm({ patientId, onDone }: { patientId: number; onDone: () => void }) {
  const [email, setEmail] = useState("");
  const [level, setLevel] = useState<AccessLevel>("full");
  const grant = useMutation({
    mutationFn: () => grantAccess(patientId, email, level),
    onSuccess: () => {
      setEmail("");
      onDone();
    },
  });
  return (
    <form
      className="mt-1 flex flex-wrap items-center gap-2 text-xs"
      onSubmit={(e) => {
        e.preventDefault();
        if (email.trim()) grant.mutate();
      }}
    >
      <input type="email" className="rounded border px-2 py-1" placeholder="therapist@practice.com" value={email} onChange={(e) => setEmail(e.target.value)} />
      <select className="rounded border px-2 py-1" value={level} onChange={(e) => setLevel(e.target.value as AccessLevel)}>
        <option value="full">full access</option>
        <option value="read_only">read-only</option>
      </select>
      <button className="text-blue-600 hover:underline disabled:opacity-50" disabled={grant.isPending || !email.trim()}>
        Give access
      </button>
      {grant.error && <span className="text-red-600">{grant.error.message}</span>}
    </form>
  );
}

// ---------- Audit log ----------

const PAGE = 100;

function AuditLogSection() {
  const therapists = useQuery({ queryKey: ["admin-therapists"], queryFn: getAdminTherapists });
  const patients = useQuery({ queryKey: ["admin-patients"], queryFn: getAdminPatients });
  const [therapistId, setTherapistId] = useState("");
  const [patientId, setPatientId] = useState("");
  const [action, setAction] = useState("");
  const [offset, setOffset] = useState(0);
  const filters = {
    therapist_id: therapistId ? Number(therapistId) : undefined,
    patient_id: patientId ? Number(patientId) : undefined,
    action: action.trim() || undefined,
    offset,
  };
  const log = useQuery({ queryKey: ["audit-log", filters], queryFn: () => getAuditLog(filters) });
  const reset = <T,>(set: (v: T) => void) => (v: T) => {
    set(v);
    setOffset(0);
  };

  return (
    <section className={card}>
      <h2 className="text-lg font-semibold">Audit log</h2>
      <p className="mb-3 text-sm text-slate-500">Who opened or changed what, and when. Newest first. Deleted patients show as "Deleted patient #n".</p>
      <div className="mb-3 flex flex-wrap gap-2 text-sm">
        <select aria-label="Filter by therapist" className="rounded border p-1.5" value={therapistId} onChange={(e) => reset(setTherapistId)(e.target.value)}>
          <option value="">All therapists</option>
          {therapists.data?.map((t) => (
            <option key={t.therapist_id} value={t.therapist_id}>
              {t.name}
            </option>
          ))}
        </select>
        <select aria-label="Filter by patient" className="rounded border p-1.5" value={patientId} onChange={(e) => reset(setPatientId)(e.target.value)}>
          <option value="">All patients</option>
          {patients.data?.map((p) => (
            <option key={p.patient_id} value={p.patient_id}>
              {p.name}
            </option>
          ))}
        </select>
        <input aria-label="Filter by action" className="rounded border p-1.5" placeholder="Action, e.g. view_patient" value={action} onChange={(e) => reset(setAction)(e.target.value)} />
      </div>
      {log.error && <p className="text-sm text-red-600">{log.error.message}</p>}
      <div className="max-h-96 overflow-y-auto">
        <table className="w-full text-left text-xs">
          <thead className="sticky top-0 bg-white text-slate-500">
            <tr>
              <th className="py-1 pr-2">When</th>
              <th className="pr-2">Who</th>
              <th className="pr-2">Action</th>
              <th className="pr-2">Patient</th>
              <th>IP</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {log.data?.map((row) => (
              <tr key={row.log_id}>
                <td className="py-1 pr-2 whitespace-nowrap">{new Date(row.timestamp).toLocaleString()}</td>
                <td className="pr-2">{row.therapist_name}</td>
                <td className="pr-2 font-mono">{row.action}</td>
                <td className="pr-2">{row.patient_name ?? "—"}</td>
                <td className="text-slate-400">{row.ip_address ?? ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {log.data?.length === 0 && <p className="py-2 text-sm text-slate-500">Nothing matches these filters.</p>}
      </div>
      <div className="mt-2 flex gap-3 text-sm">
        <button className="text-blue-600 disabled:opacity-40" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))}>
          ← Newer
        </button>
        <button className="text-blue-600 disabled:opacity-40" disabled={(log.data?.length ?? 0) < PAGE} onClick={() => setOffset(offset + PAGE)}>
          Older →
        </button>
      </div>
    </section>
  );
}

// ---------- AI model ----------

const PRESETS = [
  { name: "Ollama", url: "http://localhost:11434/v1" },
  { name: "LM Studio", url: "http://localhost:1234/v1" },
];

function toForm(settings: AISettings): AISettingsInput {
  return {
    provider: settings.provider === "openai" ? "litellm" : settings.provider, // older name, same thing
    base_url: settings.base_url,
    answer_model: settings.answer_model,
    summary_model: settings.summary_model,
    judge_model: settings.judge_model,
    api_key: "",
    clear_api_key: false,
    judge_live: settings.judge_live,
  };
}

function AISettingsSection() {
  const queryClient = useQueryClient();
  const saved = useQuery({ queryKey: ["ai-settings"], queryFn: getAISettings });
  const [form, setForm] = useState<AISettingsInput | null>(null);

  useEffect(() => {
    if (saved.data && form === null) setForm(toForm(saved.data));
  }, [saved.data, form]);

  const save = useMutation({
    mutationFn: saveAISettings,
    onSuccess: (settings) => {
      queryClient.setQueryData(["ai-settings"], settings);
      setForm(toForm(settings));
    },
  });
  const test = useMutation({ mutationFn: testAISettings });

  if (!form || !saved.data) return <section className={card}>Loading AI settings…</section>;
  const set = (changes: Partial<AISettingsInput>) => {
    setForm({ ...form, ...changes });
    test.reset();
  };
  const local = form.provider === "openai_compatible";

  return (
    <section className={card}>
      <h2 className="text-lg font-semibold">AI model</h2>
      <p className="mb-4 text-sm text-slate-500">
        {saved.data.source === "env"
          ? "Using the server's default settings (.env). Saving here overrides them for everyone."
          : `Saved settings${saved.data.updated_at ? `, updated ${new Date(saved.data.updated_at).toLocaleString()}` : ""}.`}
      </p>

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="sm:col-span-2">
          <label className={label} htmlFor="provider">Provider</label>
          <select id="provider" className={input} value={form.provider} onChange={(e) => set({ provider: e.target.value as AISettingsInput["provider"] })}>
            <option value="litellm">Hosted provider: OpenAI, Anthropic, Gemini, Groq, …</option>
            <option value="openai_compatible">Local model or other OpenAI-compatible server</option>
          </select>
          {!local && (
            <p className="mt-1 text-xs text-slate-500">
              The model name picks the provider: <code>gpt-4o</code>, <code>anthropic/claude-sonnet-4-5</code>,{" "}
              <code>gemini/gemini-2.5-flash</code>. Without a key here, the provider&apos;s key from the server&apos;s .env is used.
            </p>
          )}
        </div>

        {local && (
          <div className="sm:col-span-2">
            <label className={label} htmlFor="base-url">Server address</label>
            <input id="base-url" className={input} value={form.base_url ?? ""} onChange={(e) => set({ base_url: e.target.value })} placeholder="http://localhost:11434/v1" />
            <p className="mt-1 flex gap-2 text-xs text-slate-500">
              Presets:
              {PRESETS.map((preset) => (
                <button key={preset.name} type="button" className="text-blue-600 hover:underline" onClick={() => set({ base_url: preset.url })}>
                  {preset.name}
                </button>
              ))}
            </p>
          </div>
        )}

        <div>
          <label className={label} htmlFor="answer-model">Model for answers</label>
          <input id="answer-model" className={input} value={form.answer_model} onChange={(e) => set({ answer_model: e.target.value })} placeholder={local ? "llama3.1" : "gpt-4o or anthropic/claude-sonnet-4-5"} />
        </div>
        <div>
          <label className={label} htmlFor="summary-model">Model for summaries</label>
          <input id="summary-model" className={input} value={form.summary_model} onChange={(e) => set({ summary_model: e.target.value })} placeholder={local ? "llama3.1" : "gpt-4o-mini"} />
        </div>

        <div className="sm:col-span-2">
          <label className={label} htmlFor="api-key">API key</label>
          <input
            id="api-key"
            type="password"
            autoComplete="off"
            className={input}
            value={form.api_key ?? ""}
            onChange={(e) => set({ api_key: e.target.value, clear_api_key: false })}
            placeholder={saved.data.api_key_hint ? `Current: ${saved.data.api_key_hint} (leave blank to keep it)` : local ? "Usually not needed for a local model" : "The provider's API key"}
          />
          {saved.data.source === "saved" && saved.data.api_key_hint?.startsWith("…") && (
            <label className="mt-1 flex items-center gap-2 text-xs text-slate-600">
              <input type="checkbox" checked={form.clear_api_key} onChange={(e) => set({ clear_api_key: e.target.checked, api_key: "" })} />
              Remove the saved key{local ? "" : " (use the provider's key from the server's .env instead)"}
            </label>
          )}
          <p className="mt-1 text-xs text-slate-500">Stored encrypted. It's never shown again, only its last 4 characters.</p>
        </div>

        <div className="rounded border border-slate-200 p-3 sm:col-span-2">
          <label className="flex items-start gap-2 text-sm">
            <input type="checkbox" className="mt-1" checked={form.judge_live} onChange={(e) => set({ judge_live: e.target.checked })} />
            <span>
              <span className="font-medium">Check citations with an AI judge</span>
              <span className="block text-xs text-slate-500">
                A second AI call checks every claim against the records it cites and removes claims they don't support.
                Safer, but each answer takes longer and costs about twice as much.
              </span>
            </span>
          </label>
          {form.judge_live && (
            <div className="mt-3">
              <label className={label} htmlFor="judge-model">Judge model (blank = same as answers; a different model gives a more independent check)</label>
              <input id="judge-model" className={input} value={form.judge_model ?? ""} onChange={(e) => set({ judge_model: e.target.value })} />
            </div>
          )}
        </div>
      </div>

      <div className="mt-5 flex flex-wrap items-center gap-3">
        <button type="button" className="rounded border border-slate-300 px-4 py-2 text-sm disabled:opacity-50" disabled={test.isPending} onClick={() => test.mutate(form)}>
          {test.isPending ? "Testing…" : "Test connection"}
        </button>
        <button type="button" className={button} disabled={save.isPending} onClick={() => save.mutate(form)}>
          {save.isPending ? "Saving…" : "Save"}
        </button>
        {save.isSuccess && !save.isPending && <span className="text-sm text-green-700">Saved.</span>}
      </div>
      {test.data && (
        <p className={`mt-3 text-sm ${test.data.ok ? "text-green-700" : "text-red-600"}`}>
          {test.data.ok ? "✓ " : "✗ "}
          {test.data.message}
        </p>
      )}
      {(save.error || test.error) && <p className="mt-3 text-sm text-red-600">{(save.error ?? test.error)?.message}</p>}
    </section>
  );
}
