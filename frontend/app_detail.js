// ============================================================================
// Widok szczegółowy instrumentu – wykres ECharts + tabela stref S/R/D/S
// ============================================================================

const ZONE_COLOR = {
    SUPPORT: "#00c853",
    RESISTANCE: "#d32f2f",
    DEMAND: "#ff9800",
    SUPPLY: "#9c27b0"
};

const ZONE_LABEL = {
    SUPPORT: "Wsparcie",
    RESISTANCE: "Opór",
    DEMAND: "Popyt",
    SUPPLY: "Podaż"
};

function zoneColor(type) {
    return ZONE_COLOR[type] || "#666";
}

function zoneLabelText(z) {
    return (ZONE_LABEL[z.type] || z.type) + " " + formatPrice(z.lower_price) + "–" + formatPrice(z.upper_price);
}

function strengthClass(s) {
    if (s == null) return "str-low";
    if (s >= 70) return "str-high";
    if (s >= 40) return "str-med";
    return "str-low";
}

function zipSeries(candles, values) {
    const out = [];
    for (let i = 0; i < candles.length; i++) {
        const v = values[i];
        out.push([candles[i][0], v == null ? null : v]);
    }
    return out;
}

window.renderDetailHeader = function (inst) {
    const elName = document.getElementById("detailName");
    const elMeta = document.getElementById("detailMeta");
    if (!elName || !elMeta) return;
    elName.textContent = (inst.name || inst.symbol) + "  (" + (inst.symbol || "").toUpperCase() + ")";
    const runId = inst.run_id ? String(inst.run_id).slice(0, 8) : "—";
    const gen = inst.generated_at ? formatDate(inst.generated_at) : "—";
    elMeta.innerHTML =
        "Interwał: <b>" + (inst.timeframe || "—") + "</b> | " +
        "Ostatni close: <b>" + formatPrice(inst.last_close) + "</b> (" + (inst.last_close_date || "—") + ") | " +
        "Przebieg analizy: <b>" + runId + "</b> | " +
        "Wygenerowano: <b>" + gen + "</b>";
};

window.renderChart = function (inst) {
    const container = document.getElementById("chartContainer");
    if (typeof echarts === "undefined") {
        if (container) container.innerHTML = "<div style='padding:16px;color:#d32f2f;'>Biblioteka ECharts nie została załadowana. Sprawdź połączenie z Internetem.</div>";
        return;
    }
    if (!container || !inst || !inst.candles || inst.candles.length === 0) {
        if (container) container.innerHTML = "<div style='padding:16px;color:#888;'>Brak danych OHLC do wyświetlenia wykresu.</div>";
        return;
    }

    const candles = inst.candles;
    const ema9 = zipSeries(candles, inst.ema_series && inst.ema_series["9"]);
    const ema65 = zipSeries(candles, inst.ema_series && inst.ema_series["65"]);
    const ema107 = zipSeries(candles, inst.ema_series["107"]);
    const ema200 = zipSeries(candles, inst.ema_series["200"]);

    const st = inst.supertrend || { value: [], trend: [], upper: [], lower: [] };
    const stLong = [], stShort = [];
    for (let i = 0; i < candles.length; i++) {
        const t = candles[i][0];
        const val = st.value[i];
        const tr = st.trend[i];
        if (tr === 1) { stLong.push([t, val]); stShort.push([t, null]); }
        else if (tr === -1) { stLong.push([t, null]); stShort.push([t, val]); }
        else { stLong.push([t, null]); stShort.push([t, null]); }
    }

    const eslt = inst.entry_sl_tp || { direction: null, entry: null, sl: null, tp: null };

    const zones = inst.support_resistance_zones || [];
    const markAreaData = zones.map((z, zi) => ({
        name: String(zi),
        itemStyle: {
            color: zoneColor(z.type),
            opacity: (highlightedZoneIndex === zi ? 0.35 : 0.12),
            borderColor: (highlightedZoneIndex === zi ? zoneColor(z.type) : "transparent"),
            borderWidth: (highlightedZoneIndex === zi ? 2 : 0)
        },
        label: {
            show: highlightedZoneIndex === zi,
            formatter: "{c}",
            color: "#fff",
            fontSize: 10,
            position: "top",
            backgroundColor: zoneColor(z.type)
        },
        data: [{ yAxis: z.lower_price }, { yAxis: z.upper_price }]
    }));

    const markLineData = [];
    if (eslt.entry != null) markLineData.push({
        yAxis: eslt.entry,
        name: "Entry " + formatPrice(eslt.entry),
        lineStyle: { color: "#2196f3", width: 2, type: "dashed" },
        label: { position: "insideStartTop", color: "#2196f3", fontSize: 11 }
    });
    if (eslt.sl != null) markLineData.push({
        yAxis: eslt.sl,
        name: "SL " + formatPrice(eslt.sl),
        lineStyle: { color: "#d32f2f", width: 2, type: "dashed" },
        label: { position: "insideStartTop", color: "#d32f2f", fontSize: 11 }
    });
    if (eslt.tp != null) markLineData.push({
        yAxis: eslt.tp,
        name: "TP " + formatPrice(eslt.tp),
        lineStyle: { color: "#00c853", width: 2, type: "dashed" },
        label: { position: "insideEndBottom", color: "#00c853", fontSize: 11 }
    });

    const series = [
        {
            name: "Świece",
            type: "candlestick",
            data: candles,
            encode: { x: 0, open: 1, close: 2, low: 3, high: 4, tooltip: [1, 2, 3, 4] },
            itemStyle: {
                color: "#00c853",
                color0: "#d32f2f",
                borderColor: "#00c853",
                borderColor0: "#d32f2f"
            },
            markArea: cfg.zones && zones.length ? { silent: true, data: markAreaData } : undefined,
            markLine: cfg.entrySlTp && markLineData.length ? { silent: true, data: markLineData } : undefined,
            tooltip: {
                formatter: function (p) {
                    const d = new Date(p.value[0]).toLocaleString("pl-PL", {
                        day: "2-digit", month: "2-digit", year: "numeric",
                        hour: "2-digit", minute: "2-digit"
                    });
                    return (
                        "<div style=\"color:#fff;white-space:nowrap\">" + d + "</div>" +
                        "O: " + formatPrice(p.value[1]) + "<br>" +
                        "C: " + formatPrice(p.value[2]) + "<br>" +
                        "L: " + formatPrice(p.value[3]) + "<br>" +
                        "H: " + formatPrice(p.value[4])
                    );
                }
            }
        }
    ];

    if (cfg.ema9) series.push({ name: "EMA 9", type: "line", data: ema9, showSymbol: false, lineStyle: { width: 1.5, color: "#64b5f6" } });
    if (cfg.ema65) series.push({ name: "EMA 65", type: "line", data: ema65, showSymbol: false, lineStyle: { width: 1.5, color: "#ffd54f" } });
    if (cfg.ema107) series.push({ name: "EMA 107", type: "line", data: ema107, showSymbol: false, lineStyle: { width: 1.5, color: "#4fc3f7" } });
    if (cfg.ema200) series.push({ name: "EMA 200", type: "line", data: ema200, showSymbol: false, lineStyle: { width: 1.5, color: "#ba68c8" } });
    if (cfg.supertrend) {
        series.push({ name: "SuperTrend LONG", type: "line", data: stLong, showSymbol: false, lineStyle: { width: 2, color: "#00c853", type: "dashed" } });
        series.push({ name: "SuperTrend SHORT", type: "line", data: stShort, showSymbol: false, lineStyle: { width: 2, color: "#d32f2f", type: "dashed" } });
    }

    const option = {
        backgroundColor: "#0a0a0a",
        animation: false,
        tooltip: {
            trigger: "axis",
            axisPointer: { type: "cross", crossStyle: { color: "#555" } },
            backgroundColor: "rgba(20,20,20,0.92)",
            borderColor: "#333",
            textStyle: { color: "#eee" }
        },
        grid: { left: "7%", right: "6%", top: 30, bottom: 80 },
        xAxis: {
            type: "time",
            scale: true,
            boundaryGap: false,
            axisLine: { lineStyle: { color: "#333" } },
            axisLabel: { color: "#888", fontSize: 10 },
            splitLine: { lineStyle: { color: "#141414" } }
        },
        yAxis: {
            scale: true,
            axisLine: { lineStyle: { color: "#333" } },
            axisLabel: { color: "#888", fontSize: 10 },
            splitLine: { lineStyle: { color: "#141414" } }
        },
        dataZoom: [
            { type: "inside", xAxisIndex: 0, filterMode: "none", throttle: 50 },
            {
                type: "slider", xAxisIndex: 0, bottom: 45, height: 18,
                borderColor: "#333", background: "#1a1a1a",
                dataBackground: { areaStyle: { color: "#333" } },
                selectedDataBackground: { areaStyle: { color: "#555" } },
                fillerColor: "#2a2a2a",
                handleIcon: "M10.7,11.9v-1.3H9.3v1.3c-4.9,0.3-8.8,4.4-8.8,9.4c0,5,3.9,9.1,8.8,9.4v1.3h1.3v-1.3c4.9-0.3,8.8-4.4,8.8-9.4C19.5,16.3,15.6,12.2,10.7,11.9z",
                handleSize: "80%", handleStyle: { color: "#d32f2f" }
            }
        ],
        series: series
    };

    if (!window.chart) {
        window.chart = echarts.init(container, null, { renderer: "canvas" });
        window.chart.setOption(option);
        window.addEventListener("resize", () => window.chart.resize());
        window.chart.on("click", function (params) {
            if (params && params.componentType === "markArea" && params.dataIndex != null) {
                const idx = Number(params.dataIndex);
                if (!isNaN(idx)) highlightZone(idx);
            }
        });
    } else {
        window.chart.setOption(option);
    }
    window.chart.resize();
};

window.resetChartZoom = function () {
    if (window.chart) {
        window.chart.dispatchAction({ type: "dataZoom", start: 0, end: 100, xAxisIndex: 0 });
    }
};

window.highlightZone = function (idx) {
    highlightedZoneIndex = idx;
    const inst = getInstrument(currentTimeframe, currentInstrument);
    if (inst) {
        renderChart(inst);
        renderZonesTable(inst);
    }
};

window.renderZonesTable = function (inst) {
    var tbody = document.getElementById("zonesTableBody");
    var empty = document.getElementById("zonesEmpty");
    var countEl = document.getElementById("zonesCount");
    var tableEl = document.getElementById("zonesTable");
    if (!tbody) return;

    var zones = inst.support_resistance_zones || [];
    var current = inst.last_close;

    var filtered = zones.filter(function (z) {
        if (zoneFilter === "all") return true;
        if (["SUPPORT", "RESISTANCE", "DEMAND", "SUPPLY"].indexOf(zoneFilter) !== -1) return z.type === zoneFilter;
        if (["D1", "W1", "MN1"].indexOf(zoneFilter) !== -1) return z.timeframe === zoneFilter;
        if (["AKTUALNE", "PRZEBITA"].indexOf(zoneFilter) !== -1) return z.status === zoneFilter;
        return true;
    });

    filtered.sort(function (a, b) {
        var da = Math.abs((a.center_price || 0) - (current || 0));
        var db = Math.abs((b.center_price || 0) - (current || 0));
        return da - db;
    });

    if (empty && tableEl) {
        if (filtered.length === 0) {
            empty.classList.remove("hidden");
            tableEl.style.display = "none";
        } else {
            empty.classList.add("hidden");
            tableEl.style.display = "";
        }
    }
    if (countEl) countEl.textContent = filtered.length;

    tbody.innerHTML = "";
    filtered.forEach(function (z) {
        var origIdx = zones.indexOf(z);
        var dist = current != null ? distancePct(z.center_price, current) : "—";
        var tr = document.createElement("tr");
        tr.setAttribute("data-orig", origIdx);
        if (origIdx === highlightedZoneIndex) tr.classList.add("selected");
        tr.addEventListener("click", function () { highlightZone(origIdx); });

        var typeCls = "t-" + (z.type || "").toUpperCase();
        var statusCls = "status-" + (z.status || "AKTUALNE");

        tr.innerHTML =
            "<td><span class=\"type-badge " + escapeHtml(typeCls) + "\">" + escapeHtml(z.type || "") + "</span></td>" +
            "<td>" + formatPrice(z.lower_price) + "</td>" +
            "<td>" + formatPrice(z.upper_price) + "</td>" +
            "<td>" + formatPrice(z.center_price) + "</td>" +
            "<td><span class=\"strength-cell " + strengthClass(z.strength) + "\">" + (z.strength != null ? z.strength : "—") + "</span></td>" +
            "<td>" + (z.touches != null ? z.touches : "—") + "</td>" +
            "<td>" + escapeHtml(z.timeframe || "") + "</td>" +
            "<td>" + (z.last_test ? formatDate(z.last_test) : "—") + "</td>" +
            "<td class=\"" + statusCls + "\">" + escapeHtml(z.status || "") + "</td>" +
            "<td>" + dist + "</td>" +
            "<td><button class=\"btn-zone\" data-orig=\"" + origIdx + "\">Pokaż</button></td>";
        tbody.appendChild(tr);
    });

    tbody.querySelectorAll(".btn-zone").forEach(function (btn) {
        btn.addEventListener("click", function (e) {
            e.stopPropagation();
            highlightZone(Number(btn.getAttribute("data-orig")));
        });
    });
};

// ============================================================================
// Inicjalizacja zdarzeń widoku szczegółowego
// ============================================================================
(function initDetailEvents() {
    var btnBack = document.getElementById("btnBack");
    var btnReset = document.getElementById("btnResetZoom");
    var filters = document.getElementById("zoneFilters");

    if (btnBack) btnBack.addEventListener("click", function () {
        currentInstrument = null;
        highlightedZoneIndex = null;
        switchView("home");
    });

    if (btnReset) btnReset.addEventListener("click", function () {
        resetChartZoom();
    });

    ["cfgEma9", "cfgEma65", "cfgEma107", "cfgEma200", "cfgSupertrend", "cfgZones", "cfgEntrySlTp"].forEach(function (id) {
        var el = document.getElementById(id);
        if (!el) return;
        var key = id.replace("cfg", "").toLowerCase();
        el.addEventListener("change", function () {
            cfg[key] = el.checked;
            var inst = getInstrument(currentTimeframe, currentInstrument);
            if (inst) renderChart(inst);
        });
    });

    if (filters) {
        filters.addEventListener("click", function (e) {
            var btn = e.target.closest(".filt");
            if (!btn) return;
            var f = btn.getAttribute("data-filtr");
            filters.querySelectorAll(".filt").forEach(function (b) { b.classList.remove("active"); });
            btn.classList.add("active");
            zoneFilter = f;
            var inst = getInstrument(currentTimeframe, currentInstrument);
            if (inst) renderZonesTable(inst);
        });
    }
})();