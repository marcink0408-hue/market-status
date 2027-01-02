import { initializeApp } from "https://www.gstatic.com/firebasejs/10.12.2/firebase-app.js";
import { getDatabase, ref, onValue } from "https://www.gstatic.com/firebasejs/10.12.2/firebase-database.js";

const DATABASE_URL = "https://marcin-dom-default-rtdb.europe-west1.firebasedatabase.app";
const ORDER = ["Indeksy", "Surowce", "Waluty", "Krypto"];

function fmtDateTime(iso) {
  if (!iso) return "–";
  const d = new Date(iso);
  if (isNaN(d.getTime())) return "–";
  return d.toLocaleString("pl-PL", { timeZone: "Europe/Warsaw", day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

function fmtDate(iso) {
  if (!iso) return "–";
  const d = new Date(iso);
  if (isNaN(d.getTime())) return "–";
  return d.toLocaleDateString("pl-PL", { timeZone: "Europe/Warsaw", day: "2-digit", month: "2-digit" });
}

function escapeHtml(t) {
  const d = document.createElement("div"); d.textContent = t; return d.innerHTML;
}

function tileFor(inst) {
  const el = document.createElement("div");
  el.className = "tile";
  if (inst.status === "BRAK DANYCH") {
    el.classList.add("tile-missing");
    const name = document.createElement("div"); name.className = "tile-name"; name.textContent = inst.name;
    const t = document.createElement("div"); t.className = "tile-missing-text"; t.textContent = "Brak danych";
    el.appendChild(name); el.appendChild(t);
    return el;
  }
  const name = document.createElement("div"); name.className = "tile-name"; name.textContent = inst.name;
  const arrow = document.createElement("div");
  arrow.className = "tile-arrow " + (inst.trend === "WZROSTOWY" ? "up" : "down");
  arrow.textContent = inst.trend === "WZROSTOWY" ? "▲" : "▼";
  el.appendChild(name); el.appendChild(arrow);
  const dotWrap = document.createElement("div"); dotWrap.className = "tile-dot";
  const dot = document.createElement("div"); dot.className = "dot";
  if (inst.cross_fresh && inst.cross) {
    const isLong = inst.cross === "LONG";
    dot.classList.add(isLong ? "long" : "short");
    const lbl = document.createElement("span"); lbl.textContent = isLong ? "LONG" : "SHORT";
    dot.appendChild(lbl);
    const dt = document.createElement("div"); dt.className = "tile-date"; dt.textContent = "świeca " + fmtDate(inst.cross_date);
    dotWrap.appendChild(dot); dotWrap.appendChild(dt);
  } else {
    dot.classList.add("gray");
  }
  dotWrap.appendChild(dot);
  el.appendChild(dotWrap);
  return el;
}

function render(data) {
  const s = document.getElementById("updatedAt");
  if (s) s.textContent = data.updated_at ? fmtDateTime(data.updated_at) : "–";

  const insts = data.instruments || [];

  const list = document.getElementById("freshList");
  list.innerHTML = "";
  const fresh = insts.filter(i => i.status !== "BRAK DANYCH" && i.cross_fresh && i.cross_date)
    .sort((a, b) => {
      const va = a.cross_date || ""; const vb = b.cross_date || "";
      if (vb < va) return 1; if (vb > va) return -1; return 0;
    });
  if (fresh.length === 0) {
    list.innerHTML = "<p style='color:var(--muted);font-size:0.9rem'>Brak nowych przecięć.</p>";
  } else {
    for (const i of fresh) {
      const item = document.createElement("div"); item.className = "fresh-item";
      const isLong = i.cross === "LONG";
      const color = isLong ? "var(--green)" : "var(--red)";
      item.innerHTML =
        "<span class='fresh-name' style='color:" + color + "'>" + escapeHtml(i.name) + "</span>" +
        "<span class='fresh-dir' style='color:" + color + "'>przecięcie " + (isLong ? "LONG" : "SHORT") + "</span>" +
        "<span class='fresh-trend' style='color:" + color + "'>trend " + i.trend + (isLong ? " ▲" : " ▼") + "</span>" +
        "<span class='fresh-date'>(świeca " + fmtDate(i.cross_date) + ")</span>";
      list.appendChild(item);
    }
  }

  const grid = document.getElementById("grid");
  grid.innerHTML = "";
  for (const cat of ORDER) {
    const items = insts.filter(i => i.category === cat);
    const group = document.createElement("div"); group.className = "group";
    const title = document.createElement("div"); title.className = "group-title"; title.textContent = cat;
    const wrap = document.createElement("div"); wrap.className = "tiles";
    for (const i of items) wrap.appendChild(tileFor(i));
    group.appendChild(title); group.appendChild(wrap);
    grid.appendChild(group);
  }
}

async function main() {
  const s = document.getElementById("updatedAt");
  if (s) s.textContent = "ładowanie…";

  try {
    const app = initializeApp({ databaseURL: DATABASE_URL });
    const db = getDatabase(app);
    onValue(ref(db, "marketStatus/public"), (snapshot) => {
      render(snapshot.val() || {});
    }, (error) => {
      console.error("Firebase read error", error);
      if (s) s.textContent = "brak danych";
    });
  } catch (e) {
    console.error("Firebase init error", e);
    if (s) s.textContent = "brak danych";
  }
}

main();