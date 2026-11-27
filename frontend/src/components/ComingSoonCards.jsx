import { useEffect, useState } from "react";
import axios from "axios";
import { MapPin } from "lucide-react";
import NotifyMeModal from "./NotifyMeModal";

const API = `${import.meta.env.VITE_BACKEND_URL}/api`;
const ICON = { tennis: "🎾", pickleball: "🏓", cricket: "🏏" };
const label = (s) => s.charAt(0).toUpperCase() + s.slice(1);

/** One "Coming soon" card per city an admin has teased. No dates or fee: players tap Notify me. */
export default function ComingSoonCards({ sport = "", search = "", city = "" }) {
  const [cards, setCards] = useState([]);
  const [notify, setNotify] = useState(null);

  useEffect(() => {
    axios.get(`${API}/coming-soon`)
      .then((r) => setCards(Array.isArray(r.data) ? r.data : []))
      .catch(() => {});
  }, []);

  const q = search.trim().toLowerCase();
  const shown = cards.filter((c) =>
    (!sport || sport === "all" || c.sports.includes(sport)) &&
    (!city || c.city.toLowerCase() === city.toLowerCase()) &&
    (!q || c.city.toLowerCase().includes(q) || c.title.toLowerCase().includes(q)));
  if (shown.length === 0) return null;

  return (
    <section className="mt-10" data-testid="group-coming-soon">
      <h2 className="font-bold text-2xl mb-1" style={{ color: "#3D3D3D", fontFamily: "Rubik, system-ui, sans-serif" }}>Coming soon</h2>
      <p className="text-sm mb-5" style={{ color: "#5C5C5C" }}>New cities we are planning. Tap Notify me and we will tell you when yours opens.</p>
      <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
        {shown.map((c) => (
          <div key={c.id} className="bg-white p-6 flex flex-col" style={{ border: "1px solid #E5E7EB", borderTop: "4px solid #F2A922" }} data-testid={`coming-soon-${c.id}`}>
            <p className="text-xs font-bold uppercase tracking-widest" style={{ color: "#008F70" }}>Coming soon</p>
            <h3 className="font-bold text-xl mt-2" style={{ color: "#1D1D1D", fontFamily: "Rubik, system-ui, sans-serif" }}>{c.title}</h3>
            <p className="flex items-center gap-1.5 text-sm mt-1" style={{ color: "#4C4C4C" }}>
              <MapPin className="w-4 h-4" aria-hidden="true" /> {c.city}{c.state ? `, ${c.state}` : ""}
            </p>
            <p className="text-sm mt-3 font-medium" style={{ color: "#1D1D1D" }}>
              {c.sports.map((s) => `${ICON[s] || ""} ${label(s)}`).join("   ")}
            </p>
            <button
              onClick={() => setNotify(c)}
              className="mt-5 self-start text-sm font-bold uppercase tracking-wider px-5 py-2.5 transition-colors hover:bg-[#1D1D1D] hover:text-white"
              style={{ background: "#F2A922", color: "#1D1D1D" }}
              data-testid={`coming-soon-notify-${c.id}`}
            >
              Notify me
            </button>
          </div>
        ))}
      </div>
      {notify && <NotifyMeModal key={notify.id} isOpen onClose={() => setNotify(null)} city={notify.city} sports={notify.sports} />}
    </section>
  );
}
