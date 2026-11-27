import { useEffect, useState } from "react";
import axios from "axios";

const API = `${import.meta.env.VITE_BACKEND_URL}/api/coming-soon/admin`;
const FORMATS = [["singles", "Singles"], ["doubles", "Doubles"], ["mixed_doubles", "Mixed doubles"]];
const label = (s) => s.charAt(0).toUpperCase() + s.slice(1);
const field = "text-sm px-3 py-2 border border-gray-200 bg-white";
const outline = { border: "1px solid #E5E7EB", color: "#4C4C4C" };
const blank = { city: "", state: "", title: "", sports: null, formats: ["singles", "doubles"], start_date: "", end_date: "", season: "", max_players: 16 };

const toggle = (list, v) => (list.includes(v) ? list.filter((x) => x !== v) : [...list, v]);

function Checks({ options, value, onChange, name }) {
  return (
    <div className="flex flex-wrap gap-4">
      {options.map(([id, text]) => (
        <label key={id} className="flex items-center gap-1.5 text-sm">
          <input type="checkbox" checked={value.includes(id)} onChange={() => onChange(toggle(value, id))} data-testid={`${name}-${id}`} />
          {text}
        </label>
      ))}
    </div>
  );
}

function downloadCsv(card) {
  const cell = (v) => `"${String(v).replace(/^[=+\-@]/, "'$&").replace(/"/g, '""')}"`;
  const rows = [["email", "sport", "city"], ...card.subscribers.map((s) => [s.email, s.sport, card.city])];
  const url = URL.createObjectURL(new Blob([rows.map((r) => r.map(cell).join(",")).join("\n")], { type: "text/csv" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = `notify-me-${card.city.toLowerCase().replace(/\s+/g, "-")}.csv`;
  a.click();
  URL.revokeObjectURL(url);
}

/** Admin: Coming Soon city cards (with Notify Me demand), Launch, and quick multi-sport league create. */
export default function ComingSoonAdmin({ onLeaguesChanged }) {
  const [data, setData] = useState({ cards: [], sports: [], contact_visible: false });
  const [mode, setMode] = useState(null);   // null | "card" | "quick" | a card being launched
  const [form, setForm] = useState(blank);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState({ text: "", error: false });

  const load = () => axios.get(API, { withCredentials: true })
    .then((r) => setData(r.data))
    .catch((e) => setMsg({ text: e.response?.data?.detail || "Could not load Coming Soon cities", error: true }));
  useEffect(() => { load(); }, []);

  const set = (k) => (v) => setForm((f) => ({ ...f, [k]: v }));
  const input = (k) => ({ value: form[k], onChange: (e) => set(k)(e.target.value), className: field, "data-testid": `coming-soon-${k}` });
  const sports = form.sports ?? data.sports;
  const open = (m) => { setMode(m); setForm(blank); setMsg({ text: "", error: false }); };
  const launching = mode && typeof mode === "object" ? mode : null;
  const dates = { start_date: form.start_date, end_date: form.end_date, formats: form.formats, season: form.season, max_players: Number(form.max_players) };
  const summary = (r) => `Created ${r.created.length} league(s)${r.skipped.length ? `, ${r.skipped.length} already existed` : ""}.`;

  const run = async (request, done) => {
    setBusy(true);
    setMsg({ text: "", error: false });
    try {
      const r = await request();
      setMode(null);
      setMsg({ text: done(r.data), error: false });
      load();
      onLeaguesChanged?.();
    } catch (e) {
      const d = e.response?.data?.detail;
      setMsg({ text: typeof d === "string" ? d : "That did not work. Check the fields and try again.", error: true });
      load();
    } finally {
      setBusy(false);
    }
  };

  const submit = (e) => {
    e.preventDefault();
    const opts = { withCredentials: true };
    if (mode === "card") {
      run(() => axios.post(API, { city: form.city, state: form.state, title: form.title, sports }, opts), () => "Coming Soon card added.");
    } else if (mode === "quick") {
      run(() => axios.post(`${API}/quick-leagues`, { ...dates, city: form.city, sports }, opts),
        (r) => `${summary(r)} ${r.city_open ? "" : "The city is not open yet, so the leagues show as Opens soon and no email was sent."}`);
    } else {
      if (!window.confirm(`Launch ${launching.city}? This creates the leagues, opens the city and emails ${launching.people} person(s). Emails cannot be recalled.`)) return;
      run(() => axios.post(`${API}/${launching.id}/launch`, dates, opts),
        (r) => `${launching.city} launched. ${summary(r)}`);
    }
  };

  const remove = (card) => {
    if (!window.confirm(`Remove the ${card.city} card? Notify Me requests are kept.`)) return;
    run(() => axios.delete(`${API}/${card.id}`, { withCredentials: true }), () => "Card removed.");
  };

  return (
    <div className="mb-6 bg-white rounded-none" style={{ border: "1px solid #E5E7EB" }} data-testid="coming-soon-admin">
      <div className="p-5 flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3">
        <h2 className="font-heading font-bold text-lg" style={{ color: "#3D3D3D" }}>Coming Soon cities ({data.cards.length})</h2>
        <div className="flex flex-wrap gap-2">
          <button onClick={() => open("quick")} className="px-4 py-2 text-sm font-medium" style={outline} data-testid="btn-quick-leagues">Quick create leagues</button>
          <button onClick={() => open("card")} className="px-4 py-2 text-sm font-semibold" style={{ background: "#F2A922", color: "#1D1D1D" }} data-testid="btn-add-coming-soon">+ Coming Soon City</button>
        </div>
      </div>

      {msg.text && <p className="px-5 pb-3 text-sm" style={{ color: msg.error ? "#DC2626" : "#008F70" }} role="status" data-testid="coming-soon-msg">{msg.text}</p>}

      {mode && (
        <form onSubmit={submit} className="px-5 pb-5 space-y-3" data-testid="coming-soon-form">
          <p className="text-sm font-semibold" style={{ color: "#1D1D1D" }}>
            {mode === "card" ? "New card: Notify Me only, no dates or fee" : mode === "quick" ? "Create leagues for several sports at once" : `Launch ${launching.city}`}
          </p>
          {!launching && (
            <>
              <div className="flex flex-wrap gap-2">
                <input {...input("city")} placeholder="City, e.g. Austin" required />
                {mode === "card" && <input {...input("state")} placeholder="State, e.g. TX" maxLength={2} />}
                {mode === "card" && <input {...input("title")} placeholder={form.city ? `${form.city} League` : "Title (optional)"} maxLength={80} />}
              </div>
              <Checks name="coming-soon-sport" options={data.sports.map((s) => [s, label(s)])} value={sports} onChange={set("sports")} />
            </>
          )}
          {mode !== "card" && (
            <>
              <Checks name="coming-soon-format" options={FORMATS} value={form.formats} onChange={set("formats")} />
              <div className="flex flex-wrap items-center gap-2 text-sm">
                <label className="flex items-center gap-1.5">Start <input type="date" required {...input("start_date")} /></label>
                <label className="flex items-center gap-1.5">End <input type="date" required {...input("end_date")} /></label>
                <input {...input("season")} placeholder="Season name, e.g. Spring 2027" />
                <label className="flex items-center gap-1.5">Max players <input type="number" min={2} max={256} {...input("max_players")} style={{ width: 90 }} /></label>
              </div>
              <p className="text-xs" style={{ color: "#6B7280" }}>Standard prices apply: Singles $9.99 per player, Doubles and Mixed $19.99 per team.</p>
            </>
          )}
          <div className="flex gap-2">
            <button type="submit" disabled={busy} className="px-4 py-2 text-sm font-semibold text-white disabled:opacity-60" style={{ background: "#008F70" }} data-testid="coming-soon-submit">
              {busy ? "Working..." : mode === "card" ? "Add card" : mode === "quick" ? "Create leagues" : "Launch city"}
            </button>
            <button type="button" onClick={() => setMode(null)} className="px-4 py-2 text-sm" style={outline}>Cancel</button>
          </div>
        </form>
      )}

      {data.cards.map((c) => (
        <div key={c.id} className="px-5 py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2" style={{ borderTop: "1px solid #F3F4F6" }} data-testid={`coming-soon-row-${c.id}`}>
          <div>
            <p className="text-sm font-semibold" style={{ color: "#1D1D1D" }}>{c.title} <span className="font-normal" style={{ color: "#6B7280" }}>· {c.city}{c.state ? `, ${c.state}` : ""}</span></p>
            <p className="text-xs" style={{ color: "#4C4C4C" }}>
              {c.people} asked to be notified · {c.sports.map((s) => `${label(s)} ${c.counts[s] || 0}`).join(" · ")}
            </p>
          </div>
          <div className="flex gap-3">
            {data.contact_visible && c.subscribers?.length > 0 && (
              <button onClick={() => downloadCsv(c)} className="text-xs font-bold" style={{ color: "#4C4C4C" }} data-testid={`coming-soon-csv-${c.id}`}>Emails CSV</button>
            )}
            <button onClick={() => open(c)} className="text-xs font-bold" style={{ color: "#008F70" }} data-testid={`coming-soon-launch-${c.id}`}>Launch</button>
            <button onClick={() => remove(c)} className="text-xs font-bold text-red-500" data-testid={`coming-soon-delete-${c.id}`}>Remove</button>
          </div>
        </div>
      ))}
    </div>
  );
}
