import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import axios from "axios";
import { useAuth } from "../contexts/AuthContext";
import useDocumentMeta from "../hooks/useDocumentMeta";
import { SCORING, cupDates } from "../utils/cups";

const API = `${import.meta.env.VITE_BACKEND_URL}/api/cups`;
const box = { border: "1px solid #E5E7EB" };
const heading = { color: "#1D1D1D", fontFamily: "Rubik, system-ui, sans-serif" };
const STATUS = { upcoming: "Starting soon", live: "Live now", ended: "Finished", cancelled: "Cancelled" };

function Facts({ cup }) {
  return (
    <p className="text-sm mt-1" style={{ color: "#4C4C4C" }}>
      <span className="capitalize">{cup.sport} {cup.format}</span> · {cupDates(cup)} · {SCORING[cup.scoring]?.label}
    </p>
  );
}

export function CupList() {
  const [cups, setCups] = useState(null);
  useDocumentMeta({ title: "Cups | VENLAX Sports", description: "Short tennis and pickleball challenge events." });
  useEffect(() => { axios.get(API).then((r) => setCups(r.data)).catch(() => setCups([])); }, []);
  return (
    <div className="max-w-4xl mx-auto px-4 sm:px-6 py-10">
      <h1 className="font-bold text-3xl" style={heading}>Cups</h1>
      <p className="text-sm mt-1" style={{ color: "#4C4C4C" }}>Short, free challenge events. Play, confirm the score, climb the table.</p>
      {cups === null && <p className="mt-8 text-sm">Loading...</p>}
      {cups?.length === 0 && <p className="mt-8 text-sm" data-testid="cups-empty">No cups are open right now.</p>}
      <div className="grid sm:grid-cols-2 gap-4 mt-8">
        {cups?.map((c) => (
          <Link key={c.slug} to={`/cups/${c.slug}`} className="bg-white p-6 hover:shadow-md transition-shadow" style={box} data-testid={`cup-card-${c.slug}`}>
            <p className="text-xs font-bold uppercase tracking-widest" style={{ color: "#008F70" }}>{STATUS[c.status]}</p>
            <h2 className="font-bold text-xl mt-2" style={heading}>{c.title}</h2>
            <Facts cup={c} />
          </Link>
        ))}
      </div>
    </div>
  );
}

export default function CupDetail() {
  const { slug } = useParams();
  const { user, loading } = useAuth();
  const [cup, setCup] = useState(null);
  const [error, setError] = useState("");
  const [agreed, setAgreed] = useState(false);
  const [note, setNote] = useState("");
  useDocumentMeta({ title: `${cup?.title || "Cup"} | VENLAX Sports`, description: cup?.description || "A VENLAX challenge cup.", noindex: cup?.visibility !== "public" });

  const load = useCallback(() => axios.get(`${API}/${slug}`, { withCredentials: true })
    .then((r) => setCup(r.data)).catch(() => setError("This cup was not found.")), [slug]);
  useEffect(() => { if (!loading) load(); }, [loading, load]);

  const call = async (request) => {
    setError("");
    try { await request(); await load(); }
    catch (e) { setError(e.response?.data?.detail || "Something went wrong. Try again."); }
  };
  const share = async () => {
    const url = window.location.href;
    try {
      if (navigator.share) await navigator.share({ title: cup.title, url });
      else { await navigator.clipboard.writeText(url); setNote("Link copied."); }
    } catch { /* share cancelled */ }
  };

  if (!cup) return <div className="max-w-3xl mx-auto px-4 py-10 text-sm">{error || "Loading..."}</div>;
  const open = cup.status === "upcoming" || cup.status === "live";
  const winners = cup.status === "ended" ? (cup.standings || []).filter((r) => r.rank === 1) : [];

  return (
    <div className="max-w-3xl mx-auto px-4 sm:px-6 py-10" data-testid="cup-detail">
      {cup.cover_url && <img src={cup.cover_url} alt="" className="w-full h-48 object-cover mb-6" />}
      <p className="text-xs font-bold uppercase tracking-widest" style={{ color: "#008F70" }}>{STATUS[cup.status]}</p>
      <h1 className="font-bold text-3xl mt-1" style={heading}>{cup.title}</h1>
      <Facts cup={cup} />
      {cup.venue && <p className="text-sm" style={{ color: "#4C4C4C" }}>Venue: {cup.venue}</p>}
      {(cup.rating_min != null || cup.rating_max != null) && <p className="text-sm" style={{ color: "#4C4C4C" }}>Skill rating: {cup.rating_min ?? "any"} to {cup.rating_max ?? "any"}</p>}
      {cup.description && <p className="text-sm mt-4 whitespace-pre-line" style={{ color: "#1D1D1D" }}>{cup.description}</p>}

      <div className="bg-white p-5 mt-6 text-sm" style={box}>
        <p className="font-bold" style={heading}>How it works</p>
        <p className="mt-1" style={{ color: "#4C4C4C" }}>
          Challenge another player in this cup from <Link to="/challenges" className="underline">Challenge a player</Link>, play, and report the score.
          It counts when your opponent confirms it. {SCORING[cup.scoring]?.rule} The same two sides count at most twice.
          {cup.format === "doubles" && " All four players must be in the cup."}
        </p>
      </div>

      {winners.length > 0 && <p className="mt-6 font-bold text-lg" style={heading} data-testid="cup-winner">Winner: {winners.map((w) => w.name).join(", ")}</p>}

      <div className="flex flex-wrap items-center gap-3 mt-6">
        {open && !user && <Link to="/auth" className="text-sm font-bold uppercase tracking-wider px-5 py-2.5" style={{ background: "#F2A922", color: "#1D1D1D" }} data-testid="cup-signin">Sign in to join</Link>}
        {open && user && !cup.joined && !cup.full && (
          <>
            <label className="flex items-center gap-2 text-sm w-full">
              <input type="checkbox" checked={agreed} onChange={(e) => setAgreed(e.target.checked)} data-testid="cup-agree" />
              <span>I am 18 or older and accept the <Link to="/waiver" className="underline">waiver</Link>.</span>
            </label>
            <button disabled={!agreed} onClick={() => call(() => axios.post(`${API}/${slug}/join`, { adult_and_waiver: true }, { withCredentials: true }))} className="text-sm font-bold uppercase tracking-wider px-5 py-2.5 disabled:opacity-50" style={{ background: "#F2A922", color: "#1D1D1D" }} data-testid="cup-join">Join this cup</button>
          </>
        )}
        {open && cup.full && !cup.joined && <p className="text-sm">This cup is full.</p>}
        {open && cup.joined && <button onClick={() => window.confirm("Leave this cup?") && call(() => axios.delete(`${API}/${slug}/join`, { withCredentials: true }))} className="text-sm underline" data-testid="cup-leave">Leave cup</button>}
        <button onClick={share} className="text-sm font-semibold px-4 py-2" style={box} data-testid="cup-share">Share</button>
        {note && <span className="text-sm" role="status">{note}</span>}
      </div>
      {error && <p className="text-sm mt-3" style={{ color: "#DC2626" }} role="alert">{error}</p>}

      {cup.standings && (
        <div className="bg-white mt-8 overflow-x-auto" style={box}>
          <table className="w-full text-sm" data-testid="cup-standings">
            <thead><tr className="text-left text-xs uppercase tracking-wide" style={{ color: "#6B7280" }}>
              <th className="px-4 py-3">#</th><th className="px-4 py-3">Player</th><th className="px-4 py-3">Played</th><th className="px-4 py-3">Wins</th><th className="px-4 py-3">Points</th>
            </tr></thead>
            <tbody>
              {cup.standings.length === 0 && <tr><td colSpan={5} className="px-4 py-6 text-center">No players yet. Be the first.</td></tr>}
              {cup.standings.map((r) => (
                <tr key={r.player_id} style={{ borderTop: "1px solid #F3F4F6", fontWeight: r.player_id === cup.my_id ? 700 : 400 }}>
                  <td className="px-4 py-2">{r.rank ?? "-"}</td><td className="px-4 py-2">{r.name}</td>
                  <td className="px-4 py-2">{r.played}</td><td className="px-4 py-2">{r.wins}</td><td className="px-4 py-2">{r.points}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
