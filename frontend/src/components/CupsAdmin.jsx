import { useEffect, useState } from "react";
import axios from "axios";
import { activeSportIds } from "../config/platformConfig";
import { SCORING, cupDates } from "../utils/cups";

const API = `${import.meta.env.VITE_BACKEND_URL}/api/cups/admin`;
const field = "text-sm px-3 py-2 border border-gray-200 bg-white w-full";
const outline = { border: "1px solid #E5E7EB" };
const blank = {
  title: "", description: "", sport: activeSportIds[0], format: "singles", scoring: "play_more", visibility: "public",
  starts_on: "", ends_on: "", max_players: 32, rating_min: "", rating_max: "", venue: "", cover_url: "",
};

function Field({ label, children }) {
  return <label className="block text-xs font-semibold text-gray-600">{label}<span className="block mt-1">{children}</span></label>;
}

/** Admin: create, edit and delete cups, and remove players from them. */
export default function CupsAdmin() {
  const [cups, setCups] = useState([]);
  const [form, setForm] = useState(null);   // null, or the cup being created (no slug) or edited
  const [players, setPlayers] = useState(null);
  const [msg, setMsg] = useState("");

  const load = () => axios.get(API, { withCredentials: true }).then((r) => setCups(r.data)).catch(() => setMsg("Could not load cups."));
  useEffect(() => { load(); }, []);

  const call = async (request, done) => {
    setMsg("");
    try {
      await request();
      setForm(null);
      setMsg(done);
      load();
    } catch (e) {
      const d = e.response?.data?.detail;
      setMsg(typeof d === "string" ? d : "That did not work. Check the fields.");
    }
  };

  const save = (e) => {
    e.preventDefault();
    const { slug, status, players: _p, ...body } = form;
    body.max_players = Number(body.max_players);
    body.rating_min = body.rating_min === "" || body.rating_min == null ? null : Number(body.rating_min);
    body.rating_max = body.rating_max === "" || body.rating_max == null ? null : Number(body.rating_max);
    const opts = { withCredentials: true };
    call(() => (slug ? axios.patch(`${API}/${slug}`, body, opts) : axios.post(API, body, opts)), slug ? "Cup saved." : "Cup created.");
  };

  const input = (k, props = {}) => (
    <input className={field} value={form[k] ?? ""} onChange={(e) => setForm((f) => ({ ...f, [k]: e.target.value }))} data-testid={`cup-${k}`} {...props} />
  );
  const select = (k, options) => (
    <select className={field} value={form[k]} onChange={(e) => setForm((f) => ({ ...f, [k]: e.target.value }))} data-testid={`cup-${k}`}>
      {options.map(([v, text]) => <option key={v} value={v}>{text}</option>)}
    </select>
  );
  const link = (slug) => `${window.location.origin}/cups/${slug}`;

  return (
    <div className="bg-white mt-6" style={outline} data-testid="cups-admin">
      <div className="p-5 flex justify-between items-center gap-3">
        <h3 className="font-heading font-bold text-lg" style={{ color: "#3D3D3D" }}>Cups ({cups.length})</h3>
        <button onClick={() => { setForm(blank); setMsg(""); }} className="px-4 py-2 text-sm font-semibold" style={{ background: "#F2A922", color: "#1D1D1D" }} data-testid="btn-create-cup">+ Create Cup</button>
      </div>
      {msg && <p className="px-5 pb-3 text-sm" role="status" data-testid="cups-msg">{msg}</p>}

      {form && (
        <form onSubmit={save} className="px-5 pb-5 grid sm:grid-cols-3 gap-3" data-testid="cup-form">
          <div className="sm:col-span-3"><Field label="Title">{input("title", { required: true, maxLength: 80, placeholder: "Atlanta Pickleball January Challenge" })}</Field></div>
          <Field label="Sport">{select("sport", activeSportIds.map((s) => [s, s.charAt(0).toUpperCase() + s.slice(1)]))}</Field>
          <Field label="Match type">{select("format", [["singles", "Singles"], ["doubles", "Doubles"]])}</Field>
          <Field label="Winner rule">{select("scoring", Object.entries(SCORING).map(([k, v]) => [k, v.label]))}</Field>
          <Field label="Start date">{input("starts_on", { type: "date", required: true })}</Field>
          <Field label="End date (up to 31 days)">{input("ends_on", { type: "date", required: true })}</Field>
          <Field label="Who can find it">{select("visibility", [["public", "Public: listed"], ["link_only", "Link only"]])}</Field>
          <Field label="Player cap">{input("max_players", { type: "number", min: 2, max: 256 })}</Field>
          <Field label="Lowest rating (optional)">{input("rating_min", { type: "number", step: "0.5" })}</Field>
          <Field label="Highest rating (optional)">{input("rating_max", { type: "number", step: "0.5" })}</Field>
          <div className="sm:col-span-3"><Field label="Venue or preferred courts">{input("venue", { maxLength: 200 })}</Field></div>
          <div className="sm:col-span-3"><Field label="Cover image link (https)">{input("cover_url", { type: "url", maxLength: 500 })}</Field></div>
          <div className="sm:col-span-3"><Field label="Description">
            <textarea className={field} rows={3} maxLength={1000} value={form.description} onChange={(e) => setForm((f) => ({ ...f, description: e.target.value }))} data-testid="cup-description" />
          </Field></div>
          <div className="sm:col-span-3 flex gap-3">
            <button type="submit" className="px-4 py-2 text-sm font-semibold text-white" style={{ background: "#008F70" }} data-testid="cup-submit">{form.slug ? "Save" : "Create cup"}</button>
            <button type="button" onClick={() => setForm(null)} className="text-sm underline">Cancel</button>
          </div>
        </form>
      )}

      {cups.map((c) => (
        <div key={c.slug} className="px-5 py-3" style={{ borderTop: "1px solid #F3F4F6" }} data-testid={`cup-row-${c.slug}`}>
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div>
              <p className="text-sm font-semibold" style={{ color: "#1D1D1D" }}>{c.title} <span className="font-normal capitalize" style={{ color: "#6B7280" }}>· {c.status}</span></p>
              <p className="text-xs" style={{ color: "#4C4C4C" }}>{c.sport} {c.format} · {cupDates(c)} · {SCORING[c.scoring]?.label} · {c.players.length}/{c.max_players} players · {c.visibility === "public" ? "public" : "link only"}</p>
            </div>
            <div className="flex gap-3 text-xs font-semibold">
              <a href={`/cups/${c.slug}`} style={{ color: "#B7791F" }}>View</a>
              <button onClick={() => navigator.clipboard.writeText(link(c.slug)).then(() => setMsg("Link copied."))} className="underline">Copy link</button>
              <button onClick={() => setPlayers(players === c.slug ? null : c.slug)} className="underline">Players</button>
              <button onClick={() => { setForm({ ...blank, ...c }); setMsg(""); }} className="underline" data-testid={`cup-edit-${c.slug}`}>Edit</button>
              <button onClick={() => window.confirm(`Delete "${c.title}"? This cannot be undone.`) && call(() => axios.delete(`${API}/${c.slug}`, { withCredentials: true }), "Cup deleted.")} className="underline" style={{ color: "#B42318" }} data-testid={`cup-delete-${c.slug}`}>Delete</button>
            </div>
          </div>
          {players === c.slug && (
            <ul className="mt-2 text-sm">
              {c.players.length === 0 && <li style={{ color: "#6B7280" }}>No players yet.</li>}
              {c.players.map((p) => (
                <li key={p.id} className="flex justify-between py-1">
                  {p.name}
                  <button onClick={() => window.confirm(`Remove ${p.name}?`) && call(() => axios.delete(`${API}/${c.slug}/players/${p.id}`, { withCredentials: true }), "Player removed.")} className="text-xs underline" style={{ color: "#B42318" }}>Remove</button>
                </li>
              ))}
            </ul>
          )}
        </div>
      ))}
    </div>
  );
}
