"""Frontend: renderuje dane JSON dla wybranego interwału."""

const DATA_DIR = "data"; // pliki D1.json, W1.json, MN1.json obok index.html (GitHub Pages)

let currentTimeframe = "D1";
let allData = {};

const tfBtns = document.querySelectorAll(".tf-btn");
const grid = document.getElementById("instrumentGrid");
const statusInfo = document.getElementById("statusInfo");

// Inicjalizacja przycisków interwału
tfBtns.forEach(btn => {
    btn.addEventListener("click", () => {
        tfBtns.forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        currentTimeframe = btn.dataset.tf;
        render(currentTimeframe);
    });
});

// Pobranie danych JSON dla danego interwału
async function fetchTimeframeData(tf) {
    try {
        const response = await fetch(`${DATA_DIR}/${tf.toLowerCase()}.json`, { cache: "no-cache" });
        if (!response.ok) {
            throw new Error(`HTTP ${response.status}`);
        }
        return await response.json();
    } catch (err) {
        console.error(`Błąd pobierania ${tf}:`, err);
        return null;
    }
}

// Formatowanie daty (YYYY-MM-DD)
function formatDate(isoString) {
    if (!isoString) return "—";
    const d = new Date(isoString);
    if (isNaN(d.getTime())) return "—";
    return d.toISOString().slice(0, 10);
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
        default: return "BRAK SYGNAŁU";
    }
}

function render(tf) {
    const data = allData[tf];
    if (!data) {
        statusInfo.textContent = `Brak danych dla interwału ${tf}.`;
        grid.innerHTML = "";
        return;
    }

    const instruments = data.instruments || [];
    statusInfo.textContent = `Aktualizacja: ${data.generated_at || "—"} | ${instruments.length} instrumentów`;

    grid.innerHTML = instruments.map(inst => renderCard(inst)).join("");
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
        <div class="card">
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
                    <span class="direction ${dir107 ? ('direction-' + dir107.toLowerCase()) : ''}">${dir107 || "—"}</span>
                    <span class="date">${date107}</span>
                </div>
                <div class="crossover-row">
                    <span>9/200:</span>
                    <span class="direction ${dir200 ? ('direction-' + dir200.toLowerCase()) : ''}">${dir200 || "—"}</span>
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

// Główna inicjalizacja
async function init() {
    for (const tf of ["D1", "W1", "MN1"]) {
        const data = await fetchTimeframeData(tf);
        if (data) {
            allData[tf] = data;
        }
    }
    render(currentTimeframe);
}

init();