// ============================================================================
// Widok SETUP 3 ŚREDNICH – tabela z przecięciami średnich kroczących
// ============================================================================

const setupTableBody = document.getElementById("setupTableBody");

// Formatowanie ceny dopasowane do instrumentu
function formatPrice(p) {
    if (p == null || p === undefined) return "—";
    const v = Math.abs(p);
    if (v < 1) return p.toFixed(4);
    if (v < 100) return p.toFixed(3);
    return p.toFixed(2);
}

function lightHtmlWithDate(direction, isFresh, crossDate) {
    if (!direction) {
        return `<div class="lamp-setup light-gray">
                    <div class="light light-gray dim" title="BRAK"></div>
                    <div class="lamp-date">—</div>
                </div>`;
    }
    const cls = direction === "LONG" ? "light-green" : "light-red";
    const freshCls = isFresh ? "fresh" : "dim";
    const txt = direction === "LONG" ? "LONG" : "SHORT";
    const dateTxt = crossDate ? formatDate(crossDate) : "—";
    return `<div class="lamp-setup ${cls}">
                <div class="light ${cls} ${freshCls}" title="${txt}"></div>
                <div class="lamp-date">${dateTxt}</div>
            </div>`;
}

function signalBadge(signal) {
    if (signal === "LONG") return '<span class="direction long">LONG</span>';
    if (signal === "SHORT") return '<span class="direction short">SHORT</span>';
    return '<span class="direction" style="color:#888">CZEKAJ</span>';
}

function renderSetup(tf) {
    const data = allData[tf];
    if (!data) {
        setupTableBody.innerHTML = "<tr><td colspan='10'>Brak danych dla interwału " + tf + ".</td></tr>";
        return;
    }

    const instruments = data.instruments || [];

    // Buduj wiersze
    const rows = instruments.map(inst => {
        const setupMa = inst.setup_ma;
        const closeText = inst.last_close !== null ? inst.last_close.toFixed(4) : "—";

        if (!setupMa) {
            return {
                inst,
                signal: "CZEKAJ",
                freshCount: 0,
                html: buildRowHtml(inst, closeText,
                    lightHtmlWithDate(null, false, null),
                    lightHtmlWithDate(null, false, null),
                    lightHtmlWithDate(null, false, null),
                    0, "CZEKAJ", null)
            };
        }

        const signal = setupMa.signal || "CZEKAJ";
        const freshCount = setupMa.fresh_long + setupMa.fresh_short;

        // Lampki dla 3 układów
        const setups = setupMa.setups || [];
        const lamp1Html = setups[0] ? lightHtmlWithDate(setups[0].direction, setups[0].is_fresh, setups[0].cross_date) : lightHtmlWithDate(null, false, null);
        const lamp2Html = setups[1] ? lightHtmlWithDate(setups[1].direction, setups[1].is_fresh, setups[1].cross_date) : lightHtmlWithDate(null, false, null);
        const lamp3Html = setups[2] ? lightHtmlWithDate(setups[2].direction, setups[2].is_fresh, setups[2].cross_date) : lightHtmlWithDate(null, false, null);

        return {
            inst,
            signal,
            freshCount,
            html: buildRowHtml(inst, closeText, lamp1Html, lamp2Html, lamp3Html, freshCount, signal, setupMa)
        };
    });

    // Sortowanie: najpierw LONG/SHORT, potem po liczbie świeżych przecięć malejąco
    rows.sort((a, b) => {
        const aSig = a.signal;
        const bSig = b.signal;
        const sigOrder = { "LONG": 0, "SHORT": 1, "CZEKAJ": 2 };
        const oa = sigOrder[aSig] || 99;
        const ob = sigOrder[bSig] || 99;
        if (oa !== ob) return oa - ob;
        return b.freshCount - a.freshCount;
    });

    setupTableBody.innerHTML = rows.map(r => r.html).join("");

    // Podpięcie kliknięć w wiersze
    setupTableBody.querySelectorAll("tr[data-symbol]").forEach(tr => {
        tr.addEventListener("click", () => {
            openDetail(tr.dataset.symbol);
        });
        tr.addEventListener("keydown", (e) => {
            if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                openDetail(tr.dataset.symbol);
            }
        });
    });
}

function buildRowHtml(inst, closeText, lamp1Html, lamp2Html, lamp3Html, freshCount, signal, setupMa) {
    const entry = setupMa && setupMa.entry_sl_tp ? setupMa.entry_sl_tp.entry : null;
    const sl = setupMa && setupMa.entry_sl_tp ? setupMa.entry_sl_tp.sl : null;
    const tp = setupMa && setupMa.entry_sl_tp ? setupMa.entry_sl_tp.tp : null;
    const rr = setupMa && setupMa.entry_sl_tp ? setupMa.entry_sl_tp.rr_ratio : null;

    return `<tr data-symbol="${escapeHtml(inst.symbol)}" role="button" tabindex="0">
        <td><strong>${escapeHtml(inst.name)}</strong><br><small style="color:#666">${escapeHtml(inst.group)}</small></td>
        <td>${closeText}</td>
        <td style="text-align:center">${lamp1Html}</td>
        <td style="text-align:center">${lamp2Html}</td>
        <td style="text-align:center">${lamp3Html}</td>
        <td style="text-align:center">${signalBadge(signal)}</td>
        <td>${entry != null ? formatPrice(entry) : "—"}</td>
        <td>${sl != null ? formatPrice(sl) : "—"}</td>
        <td>${tp != null ? formatPrice(tp) : "—"}</td>
        <td>${rr != null ? rr.toFixed(2) : "—"}</td>
    </tr>`;
}