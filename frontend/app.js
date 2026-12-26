const DATA_DIR = new URL("data/", document.baseURI).toString(); // katalog danych względem rzeczywistego adresu GitHub Pages

let currentTimeframe = "D1";
let allData = {};          // dane per interwał (tf -> JSON z backendu)
let currentInstrument = null;     // symbol otwartego instrumentu (widok szczegółowy)
let highlightedZoneIndex = null;  // indeks strefy wyróżnionej w tabeli
let zoneFilter = "all";
let currentView = "skaner";       // "skaner" | "setup"

let cfg = {
    ema9: true, ema65: true, ema107: true, ema200: true,
    supertrend: true, zones: true, entrySlTp: true
};

const tfBtns = document.querySelectorAll(".tf-btn");
const grid = document.getElementById("instrumentGrid");
const setupView = document.getElementById("setup-view");
const statusInfo = document.getElementById("statusInfo");
const homeView = document.getElementById("home-view");
const detailView = document.getElementById("detail-view");

const btnRefresh = document.getElementById("btnRefresh");
const refreshStatus = document.getElementById("refreshStatus");

// Klucze localStorage. Rozróżniamy:
//  - czas ostatniego UDANEGO pobrania (generated_at z pliku JSON backendu),
//  - datę ostatniej sesji giełdowej (last_close_date dostarczaną przez backend per instrument).
const STORAGE_PREFIX = "ms_";
function updatedAtKey(tf) { return STORAGE_PREFIX + "updated_at_" + tf; }
const AUTO_UPDATE_KEY = STORAGE_PREFIX + "last_auto_update";
function todayISO() { return new Date().toISOString().slice(0, 10); }

// Stan przycisku aktualizacji: 'idle' | 'working' | 'ok' | 'error'
let refreshState = "idle";

function setRefreshButton(state) {
    refreshState = state;
    btnRefresh.disabled = state === "working";
    btnRefresh.className = "btn-refresh";
    if (state === "working") {
        btnRefresh.classList.add("btn-refresh--working");
        btnRefresh.textContent = "AKTUALIZOWANIE…";
        refreshStatus.textContent = "";
        refreshStatus.className = "refresh-status";
    } else if (state === "ok") {
        btnRefresh.classList.add("btn-refresh--ok");
        btnRefresh.textContent = "AKTUALIZUJ";
    } else if (state === "error") {
        btnRefresh.classList.add("btn-refresh--error");
        btnRefresh.textContent = "AKTUALIZUJ";
    } else {
        btnRefresh.textContent = "AKTUALIZUJ";
    }
}

function showRefreshMessage(text, kind) {
    refreshStatus.textContent = text;
    refreshStatus.className = "refresh-status" + (kind ? " refresh-status--" + kind : "");
    if (kind === "ok" || kind === "error") {
        setTimeout(() => {
            if (refreshState !== "working") {
                refreshStatus.textContent = "";
                refreshStatus.className = "refresh-status";
            }
        }, 5000);
    }
}

// Inicjalizacja przycisków interwału
tfBtns.forEach(btn => {
    btn.addEventListener("click", () => {
        tfBtns.forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        currentTimeframe = btn.dataset.tf;
        render(currentTimeframe);
        if (currentInstrument) {
            refreshDetail();
        }
    });
});

// Przyciski zakładek (SKANER / SETUP 3 ŚREDNICH)
const tabBtns = document.querySelectorAll(".tab-btn");
tabBtns.forEach(btn => {
    btn.addEventListener("click", () => {
        tabBtns.forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        currentView = btn.dataset.view;
        switchView(currentView);
        if (currentInstrument) {
            refreshDetail();
        }
    });
});

// Pobranie danych JSON dla danego interwału
async function fetchTimeframeData(tf) {
    try {
        const response = await fetch(`${DATA_DIR}${tf.toLowerCase()}.json`, { cache: "no-cache" });
        if (!response.ok) {
            throw new Error(`HTTP ${response.status}`);
        }
        return await response.json();
    } catch (err) {
        console.error(`Błąd pobierania ${tf}:`, err);
        return null;
    }
}

// Zapamiętanie czasu ostatniego UDANEGO pobrania per interwał.
function storeUpdatedAt(tf, generatedAt) {
    try { localStorage.setItem(updatedAtKey(tf), generatedAt || ""); } catch (e) {}
}
function getUpdatedAt(tf) {
    try { return localStorage.getItem(updatedAtKey(tf)); } catch (e) { return null; }
}

// Formatowanie daty (YYYY-MM-DD)
function formatDate(isoString) {
    if (!isoString) return "—";
    const d = new Date(isoString);
    if (isNaN(d.getTime())) return "—";
    return d.toISOString().slice(0, 10);
}

// Formatowanie daty i godziny skróconej (YYYY-MM-DD GG:MM)
function formatDateTime(isoString) {
    if (!isoString) return "—";
    return isoString.slice(0, 16).replace("T", " ");
}

// Klasa CSS dla statusu danych
function statusClass(status) {
    switch (status) {
        case "AKTUALNE": return "";
        case "ZA MAŁO HISTORII": return "warn";
        case "BRAK DANYCH":
        case "BŁĄD POBIERANIA":
        default: return "error";
    }
}

// Światło: kolor na podstawie kierunku
function lightClass(direction) {
    switch (direction) {
        case "LONG": return "light-green";
        case "SHORT": return "light-red";
        default: return "light-gray";
    }
}

// Tekst światła
function lightText(direction) {
    switch (direction) {
        case "LONG": return "LONG";
        case "SHORT": return "SHORT";
        default: return "BRAK AKTYWNEGO SYGNAŁU";
    }
}

// Formatowanie ceny dopasowane do instrumentu
function formatPrice(p) {
    if (p == null || p === undefined) return "—";
    const v = Math.abs(p);
    if (v < 1) return p.toFixed(4);
    if (v < 100) return p.toFixed(3);
    return p.toFixed(2);
}

// Odległość procentowa strefy od aktualnej ceny
function distancePct(center, current) {
    if (!current || current <= 0) return "—";
    return (((center - current) / current) * 100).toFixed(2) + "%";
}

// Data ostatniej sesji giełdowej (maksymalna last_close_date z dostarczonych danych).
function lastSessionDate(data) {
    const dates = (data.instruments || [])
        .map(inst => inst.last_close_date)
        .filter(d => d);
    return dates.length ? dates.reduce((a, b) => (a > b ? a : b)) : "—";
}

function render(tf) {
    const data = allData[tf];
    if (!data) {
        statusInfo.textContent = `Brak danych dla interwału ${tf}.`;
        grid.innerHTML = "";
        return;
    }

    const instruments = data.instruments || [];
    const errorCount = instruments.filter(
        inst => inst.data_status === "BŁĄD POBIERANIA" || inst.data_status === "BRAK DANYCH"
    ).length;

    // Czas ostatniego UDANEGO pobrania (nie nadpisywany przy nieudanym odświeżeniu)
    // oraz data ostatniej sesji giełdowej – dwa różne pojęcia.
    const updated = data.generated_at || getUpdatedAt(tf) || "—";
    const session = lastSessionDate(data);
    let info = `Aktualizacja: ${formatDateTime(updated)} | Ostatnia sesja: ${session} | ${instruments.length} instrumentów`;
    if (errorCount) {
        info += ` | ⚠ ${errorCount} z błędem pobierania`;
    }
    statusInfo.textContent = info;

    grid.innerHTML = instruments.map(inst => renderCard(inst)).join("");
    attachCardClicks();
}

function renderCard(inst) {
    const cross107 = inst.crossover_9_107;
    const cross200 = inst.crossover_9_200;

    const dir107 = cross107 ? cross107.direction : null;
    const dir200 = cross200 ? cross200.direction : null;

    const date107 = cross107 ? formatDate(cross107.date) : "—";
    const date200 = cross200 ? formatDate(cross200.date) : "—";

    const closeText = inst.last_close !== null ? inst.last_close.toFixed(4) : "—";

    return `
        <div class="card" data-symbol="${escapeHtml(inst.symbol)}" role="button" tabindex="0">
            <div class="card-header">
                <span class="card-name">${escapeHtml(inst.name)}</span>
                <span class="card-group">${escapeHtml(inst.group)}</span>
            </div>
            <div class="card-price">${closeText}</div>
            <div class="card-status ${statusClass(inst.data_status)}">${escapeHtml(inst.data_status)}</div>

            <div class="lamps">
                <div class="lamp">
                    <div class="light ${lightClass(dir107)}" title="${lightText(dir107)}"></div>
                    <div class="lamp-label">EMA 9 / 107</div>
                </div>
                <div class="lamp">
                    <div class="light ${lightClass(dir200)}" title="${lightText(dir200)}"></div>
                    <div class="lamp-label">EMA 9 / 200</div>
                </div>
            </div>

            <div class="crossovers">
                <div class="crossover-row">
                    <span>9/107:</span>
                    <span class="direction ${dir107 ? ('direction-' + dir107.toLowerCase()) : ''}">${dir107 || "BRAK AKTYWNEGO SYGNAŁU"}</span>
                    <span class="date">${date107}</span>
                </div>
                <div class="crossover-row">
                    <span>9/200:</span>
                    <span class="direction ${dir200 ? ('direction-' + dir200.toLowerCase()) : ''}">${dir200 || "BRAK AKTYWNEGO SYGNAŁU"}</span>
                    <span class="date">${date200}</span>
                </div>
            </div>
        </div>
    `;
}

function escapeHtml(text) {
    if (!text) return text;
    const div = document.createElement("div");
    div.textContent = text;
    return div.innerHTML;
}

// --- Nawigacja między widokami (skaner <-> szczegóły instrumentu) ---

function attachCardClicks() {
    grid.querySelectorAll(".card[data-symbol]").forEach(card => {
        card.addEventListener("click", () => openDetail(card.dataset.symbol));
        card.addEventListener("keydown", (e) => {
            if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                openDetail(card.dataset.symbol);
            }
        });
    });
}

function switchView(name) {
    homeView.classList.toggle("visible", name === "home" || name === "skaner");
    setupView.classList.toggle("visible", name === "setup");
    detailView.classList.toggle("visible", name === "detail");
    if (name === "detail") {
        // Kontener musi być widoczny przed inicjalizacją ECharts (wymiary 0x0 w ukrytym elemencie).
        setTimeout(() => {
            refreshDetail();
            // Wymuszenie przeliczenia rozmiaru po pokazaniu kontenera.
            if (window.chart) {
                window.chart.resize();
            }
        }, 150);
    } else if (name === "setup") {
        if (typeof window.renderSetup === "function") {
            window.renderSetup(currentTimeframe);
        }
    }
}

function getInstrument(tf, symbol) {
    const data = allData[tf];
    if (!data) return null;
    return (data.instruments || []).find(inst => inst.symbol === symbol) || null;
}

function openDetail(symbol) {
    currentInstrument = symbol;
    highlightedZoneIndex = null;
    zoneFilter = "all";
    switchView("detail");
}

function refreshDetail() {
    const inst = getInstrument(currentTimeframe, currentInstrument);
    if (!inst) {
        statusInfo.textContent = "Brak danych dla tego instrumentu.";
        return;
    }
    if (typeof window.renderDetailHeader === "function") window.renderDetailHeader(inst);
    if (typeof window.renderChart === "function") window.renderChart(inst);
    if (typeof window.renderZonesTable === "function") window.renderZonesTable(inst);
}

// Odświeżenie wszystkich interwałów z pominięciem cache.
// userInitiated = true po kliknięciu przycisku AKTUALIZUJ (użytkownik może wywołać
// odświeżenie w dowolnym momencie); automatyczne ładowanie przy otwarciu strony
// nie ustawia tego flagi – nie uruchamia wielokrotnej aktualizacji w ciągu dnia.
async function refreshAllData(userInitiated) {
    if (userInitiated) {
        setRefreshButton("working");
    }
    let ok = 0;
    let fail = 0;
    let refreshed = false;
    for (const tf of ["D1", "W1", "MN1"]) {
        try {
            const data = await fetchTimeframeData(tf);
            if (data) {
                const previous = allData[tf];
                allData[tf] = data;
                storeUpdatedAt(tf, data.generated_at);
                ok++;
                if (!previous || previous.generated_at !== data.generated_at) {
                    refreshed = true;
                }
            } else {
                fail++;
            }
        } catch (err) {
            console.error(`Błąd odświeżania ${tf}:`, err);
            fail++;
        }
    }
    render(currentTimeframe);
    if (currentInstrument) {
        refreshDetail();
    }
    if (userInitiated) {
        if (ok > 0) {
            setRefreshButton("ok");
            const gen = allData["D1"] && allData["D1"].generated_at
                ? allData["D1"].generated_at.slice(0, 16).replace("T", " ")
                : "?";
            showRefreshMessage(
                refreshed ? `Dane zaktualizowane (${gen})` : `Dane już aktualne – brak nowej sesji (${gen})`,
                "ok"
            );
        } else {
            setRefreshButton("error");
            showRefreshMessage(
                "Błąd aktualizacji – nie udało się pobrać danych. Wyświetlane dane pochodzą z ostatniego udanego pobrania.",
                "error"
            );
        }
        setTimeout(() => setRefreshButton("idle"), 5000);
    }
    return { ok, fail };
}

// Główna inicjalizacja
async function init() {
    let loaded = 0;
    for (const tf of ["D1", "W1", "MN1"]) {
        const data = await fetchTimeframeData(tf);
        if (data) {
            allData[tf] = data;
            storeUpdatedAt(tf, data.generated_at);
            loaded++;
        }
    }
    if (loaded === 0) {
        statusInfo.textContent = "Brak danych – nie udało się pobrać plików JSON z backendu. Sprawdź połączenie lub użyj przycisku AKTUALIZUJ, aby spróbować ponownie.";
        grid.innerHTML = "<div style='padding:16px;color:#d32f2f;text-align:center;'>Brak dostępnych danych rynkowych.</div>";
        return;
    }
    render(currentTimeframe);
    if (currentView === "setup" && typeof window.renderSetup === "function") {
        window.renderSetup(currentTimeframe);
    }
}

btnRefresh.addEventListener("click", () => refreshAllData(true));

init();