// ============================================================================
// Widok szczegółowy instrumentu – wykres ECharts + tabela stref S/R/D/S
// ============================================================================

const ZONE_COLOR = {
    SUPPORT: "#00e676",
    DEMAND: "#00e676",
    RESISTANCE: "#ff1744",
    SUPPLY: "#ff1744"
};

// Widoczność poziomów jest przechowywana osobno dla instrumentu i interwału.
const hiddenZoneKeys = new Set();

function zoneVisibilityKey(zone) {
    return [
        currentInstrument || "", currentTimeframe || "",
        String(zone.type || "").toUpperCase(), String(zone.timeframe || ""),
        Number(zone.lower_price), Number(zone.upper_price), Number(zone.center_price),
        String(zone.status || ""), String(zone.last_test || ""),
        String(zone.strength ?? ""), String(zone.touches ?? "")
    ].join("|");
}

function isZoneVisible(zone) {
    return !hiddenZoneKeys.has(zoneVisibilityKey(zone));
}

window.toggleZoneVisibility = function (index) {
    const inst = getInstrument(currentTimeframe, currentInstrument);
    if (!inst || !Array.isArray(inst.support_resistance_zones)) return;
    const zone = inst.support_resistance_zones[index];
    if (!zone) return;
    const key = zoneVisibilityKey(zone);
    if (hiddenZoneKeys.has(key)) hiddenZoneKeys.delete(key);
    else hiddenZoneKeys.add(key);
    renderChart(inst);
    renderZonesTable(inst);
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
    if (!container) return;

    try {
        if (typeof window.echarts === "undefined") {
            container.innerHTML = "<div class='chart-message'>Nie załadowano biblioteki ECharts. Odśwież stronę lub sprawdź połączenie.</div>";
            return;
        }

        const candles = Array.isArray(inst && inst.candles) ? inst.candles : [];
        if (!candles.length) {
            container.innerHTML = "<div class='chart-message'>Brak świec OHLC dla tego instrumentu i interwału.</div>";
            if (window.chart) { window.chart.dispose(); window.chart = null; }
            return;
        }

        // ECharts candlestick używa dokładnie [open, close, low, high].
        // Czas jest osobną osią kategorii. Nie przekazujemy timestampu jako
        // piątej wartości świecy, bo powoduje to niejednoznaczne mapowanie wymiarów.
        const validCandles = candles.filter(c =>
            Array.isArray(c) && c.length >= 5 &&
            c.slice(0, 5).every(v => Number.isFinite(Number(v)))
        );
        if (!validCandles.length) {
            container.innerHTML = "<div class='chart-message'>Dane OHLC mają nieprawidłowy format.</div>";
            return;
        }

        const categories = validCandles.map(c => {
            const d = new Date(Number(c[0]));
            return Number.isNaN(d.getTime()) ? "" : d.toISOString().slice(0, 10);
        });
        const candleData = validCandles.map(c => [Number(c[1]), Number(c[2]), Number(c[3]), Number(c[4])]);
        const source = inst.ema_series || {};
        const seriesValues = key => {
            const values = Array.isArray(source[key]) ? source[key] : [];
            const offset = Math.max(0, candles.length - validCandles.length);
            return validCandles.map((_, i) => {
                const v = values[i + offset];
                return v == null || !Number.isFinite(Number(v)) ? null : Number(v);
            });
        };

        const st = inst.supertrend || {};
        const stValues = key => {
            const values = Array.isArray(st[key]) ? st[key] : [];
            const offset = Math.max(0, candles.length - validCandles.length);
            return validCandles.map((_, i) => {
                const v = values[i + offset];
                return v == null || !Number.isFinite(Number(v)) ? null : Number(v);
            });
        };
        const stValue = stValues("value");
        const stTrend = stValues("trend");
        const stLong = stValue.map((v, i) => Number(stTrend[i]) === 1 ? v : null);
        const stShort = stValue.map((v, i) => Number(stTrend[i]) === -1 ? v : null);

        const visibleLow = Math.min(...candleData.map(c => c[2]));
        const visibleHigh = Math.max(...candleData.map(c => c[3]));
        const allZones = Array.isArray(inst.support_resistance_zones) ? inst.support_resistance_zones : [];
        // Nie pozwól, aby wieloletnie, odległe strefy rozszerzały skalę Y
        // i spłaszczały aktualne świece. Pełna lista pozostaje w tabeli.
        const chartZones = allZones
            .map((zone, index) => ({ zone, index }))
            .filter(item => {
                const z = item.zone;
                return isZoneVisible(z) &&
                    Number.isFinite(Number(z.lower_price)) &&
                    Number.isFinite(Number(z.upper_price)) &&
                    Number(z.upper_price) >= visibleLow &&
                    Number(z.lower_price) <= visibleHigh;
            });

        const areaData = [];
        if (cfg.zones) {
            chartZones.forEach(item => {
                const z = item.zone;
                const originalIndex = item.index;
                areaData.push([
                    {
                        name: zoneLabelText(z),
                        yAxis: Number(z.lower_price),
                        itemStyle: { color: zoneColor(z.type), opacity: originalIndex === highlightedZoneIndex ? 0.34 : 0.22, borderColor: originalIndex === highlightedZoneIndex ? "#ffffff" : zoneColor(z.type), borderWidth: originalIndex === highlightedZoneIndex ? 2 : 1 }
                    },
                    { yAxis: Number(z.upper_price) }
                ]);
            });
        }

        const eslt = inst.entry_sl_tp || {};
        const markLineData = [];
        if (cfg.entrySlTp && eslt.entry != null && Number.isFinite(Number(eslt.entry))) {
            markLineData.push({ name: "Entry " + formatPrice(Number(eslt.entry)), yAxis: Number(eslt.entry), lineStyle: { color: "#2979ff", width: 2.5, type: "dashed" } });
        }
        if (cfg.entrySlTp && eslt.sl != null && Number.isFinite(Number(eslt.sl))) {
            markLineData.push({ name: "Stop Loss " + formatPrice(Number(eslt.sl)), yAxis: Number(eslt.sl), lineStyle: { color: "#ff1744", width: 2.5, type: "dashed" } });
        }
        if (cfg.entrySlTp && eslt.tp != null && Number.isFinite(Number(eslt.tp))) {
            markLineData.push({ name: "Take Profit " + formatPrice(Number(eslt.tp)), yAxis: Number(eslt.tp), lineStyle: { color: "#00e676", width: 2.5, type: "dashed" } });
        }

        const series = [{
            name: "Świece",
            type: "candlestick",
            data: candleData,
            itemStyle: {
                color: "#00e676",
                color0: "#ff1744",
                borderColor: "#00e676",
                borderColor0: "#ff1744"
            },
            markArea: areaData.length ? { silent: true, data: areaData } : undefined,
            markLine: markLineData.length ? {
                silent: true,
                symbol: ["none", "none"],
                data: markLineData,
                label: { color: "#fff", position: "insideEndTop" }
            } : undefined
        }];

        if (cfg.ema9) series.push({ name: "EMA 9", type: "line", data: seriesValues("9"), showSymbol: false, connectNulls: false, lineStyle: { width: 1.6, color: "#29b6f6" } });
        if (cfg.ema65) series.push({ name: "EMA 65", type: "line", data: seriesValues("65"), showSymbol: false, connectNulls: false, lineStyle: { width: 1.6, color: "#ffea00" } });
        if (cfg.ema107) series.push({ name: "EMA 107", type: "line", data: seriesValues("107"), showSymbol: false, connectNulls: false, lineStyle: { width: 1.6, color: "#2979ff" } });
        if (cfg.ema200) series.push({ name: "EMA 200", type: "line", data: seriesValues("200"), showSymbol: false, connectNulls: false, lineStyle: { width: 1.6, color: "#ffffff" } });
        if (cfg.supertrend) {
            series.push({ name: "SuperTrend LONG", type: "line", data: stLong, showSymbol: false, connectNulls: false, lineStyle: { width: 2.8, color: "#00e676" } });
            series.push({ name: "SuperTrend SHORT", type: "line", data: stShort, showSymbol: false, connectNulls: false, lineStyle: { width: 2.8, color: "#ff1744" } });
        }

        const option = {
            backgroundColor: "#0a0a0a",
            animation: false,
            tooltip: {
                trigger: "axis",
                axisPointer: { type: "cross" },
                backgroundColor: "rgba(20,20,20,0.96)",
                borderColor: "#444",
                textStyle: { color: "#eee" },
                formatter: function (params) {
                    const list = Array.isArray(params) ? params : [params];
                    const candle = list.find(p => p.seriesName === "Świece");
                    const v = candle && candle.data;
                    let html = "<b>" + (candle ? candle.axisValue : "") + "</b>";
                    if (Array.isArray(v)) {
                        html += "<br>Otwarcie: " + formatPrice(v[0]);
                        html += "<br>Zamknięcie: " + formatPrice(v[1]);
                        html += "<br>Minimum: " + formatPrice(v[2]);
                        html += "<br>Maksimum: " + formatPrice(v[3]);
                    }
                    list.filter(p => p.seriesName !== "Świece" && p.value != null).forEach(p => {
                        html += "<br>" + p.marker + p.seriesName + ": " + formatPrice(Number(p.value));
                    });
                    return html;
                }
            },
            legend: {
                top: 5,
                textStyle: { color: "#bbb" },
                data: series.map(s => s.name)
            },
            grid: { left: 72, right: 24, top: 42, bottom: 86 },
            xAxis: {
                type: "category",
                data: categories,
                boundaryGap: true,
                axisLine: { lineStyle: { color: "#444" } },
                axisLabel: {
                    color: "#aaa",
                    fontSize: 10,
                    hideOverlap: true,
                    interval: Math.max(1, Math.floor(categories.length / 8))
                },
                splitLine: { show: false }
            },
            yAxis: {
                type: "value",
                scale: true,
                axisLine: { show: true, lineStyle: { color: "#444" } },
                axisLabel: { color: "#aaa", formatter: value => formatPrice(value) },
                splitLine: { lineStyle: { color: "#202020" } }
            },
            dataZoom: [
                { type: "inside", xAxisIndex: 0, filterMode: "filter" },
                {
                    type: "slider", xAxisIndex: 0, bottom: 28, height: 20,
                    borderColor: "#444", backgroundColor: "#181818",
                    fillerColor: "rgba(180,180,180,0.18)",
                    handleStyle: { color: "#d32f2f" }
                }
            ],
            series
        };

        let chart = echarts.getInstanceByDom(container);
        if (!chart) chart = echarts.init(container, null, { renderer: "canvas" });
        chart.clear();
        chart.setOption(option, { notMerge: true, lazyUpdate: false });
        window.chart = chart;

        // Dopasuj skalę cenową do widocznego fragmentu po każdym przybliżeniu.
        const emaForScale = ["9", "65", "107", "200"].map(seriesValues);
        const updateVisiblePriceScale = function (start, end) {
            const from = Math.max(0, Math.floor((Number(start) || 0) / 100 * (candleData.length - 1)));
            const to = Math.min(candleData.length - 1, Math.ceil((Number(end) || 100) / 100 * (candleData.length - 1)));
            const values = [];
            for (let i = from; i <= to; i++) {
                values.push(candleData[i][2], candleData[i][3], stValue[i]);
                emaForScale.forEach(function (line) { values.push(line[i]); });
            }
            const finite = values.filter(Number.isFinite);
            if (!finite.length) return;
            let min = Math.min.apply(null, finite), max = Math.max.apply(null, finite);
            const pad = Math.max((max - min) * 0.09, Math.abs(max) * 0.001);
            min -= pad; max += pad;

            chart.setOption({ yAxis: { min: min, max: max } }, { lazyUpdate: true });
        };
        updateVisiblePriceScale(0, 100);
        chart.off("datazoom");
        chart.on("datazoom", function (event) {
            const batch = event && event.batch && event.batch[0];
            updateVisiblePriceScale(batch && batch.start != null ? batch.start : event.start,
                                    batch && batch.end != null ? batch.end : event.end);
        });
        if (!window.__marketChartResizeBound) {
            window.addEventListener("resize", () => {
                const active = document.getElementById("chartContainer");
                const instance = active && echarts.getInstanceByDom(active);
                if (instance) instance.resize();
            });
            window.__marketChartResizeBound = true;
        }
        requestAnimationFrame(() => chart.resize());
    } catch (error) {
        console.error("Nie udało się narysować wykresu:", error);
        container.innerHTML = "<div class='chart-message'>Błąd renderowania wykresu: " +
            escapeHtml(error && error.message ? error.message : String(error)) + "</div>";
    }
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
    var zones = Array.isArray(inst.support_resistance_zones) ? inst.support_resistance_zones : [];
    var current = Number(inst.last_close);
    var candles = Array.isArray(inst.candles) ? inst.candles : [];
    var lows = candles.map(function (c) { return Number(c && c[3]); }).filter(Number.isFinite);
    var highs = candles.map(function (c) { return Number(c && c[4]); }).filter(Number.isFinite);
    var chartLow = lows.length ? Math.min.apply(null, lows) : current * 0.9;
    var chartHigh = highs.length ? Math.max.apply(null, highs) : current * 1.1;

    // Odrzuć historyczne strefy poza zakresem cenowym analizowanych świec.
    var relevant = zones.map(function (z, index) { return { zone: z, index: index }; })
        .filter(function (item) {
            var low = Number(item.zone.lower_price), high = Number(item.zone.upper_price);
            return Number.isFinite(low) && Number.isFinite(high) && high >= chartLow && low <= chartHigh;
        });
    var filtered = relevant.filter(function (item) {
        var z = item.zone;
        if (zoneFilter === "all") return true;
        if (["SUPPORT", "RESISTANCE", "DEMAND", "SUPPLY"].indexOf(zoneFilter) !== -1) return z.type === zoneFilter;
        if (["D1", "W1", "MN1"].indexOf(zoneFilter) !== -1) return z.timeframe === zoneFilter;
        if (["AKTUALNE", "TESTOWANA"].indexOf(zoneFilter) !== -1) return z.status === zoneFilter;
        return true;
    });
    filtered.sort(function (a, b) {
        var za = a.zone, zb = b.zone;
        var activeA = za.status === "AKTUALNE" ? 1 : 0;
        var activeB = zb.status === "AKTUALNE" ? 1 : 0;
        if (activeA !== activeB) return activeB - activeA;
        var da = Math.abs(Number(za.center_price || 0) - current);
        var db = Math.abs(Number(zb.center_price || 0) - current);
        var sa = Number(za.strength || 0) + Number(za.touches || 0) * 1.5;
        var sb = Number(zb.strength || 0) + Number(zb.touches || 0) * 1.5;
        if (Math.abs(da - db) / Math.max(Math.abs(current), 1) < 0.025 && sa !== sb) return sb - sa;
        return da - db;
    });
    filtered = filtered.slice(0, 20);
    if (empty && tableEl) {
        if (!filtered.length) {
            empty.textContent = relevant.length ? "Brak stref spełniających wybrane filtry." : "Brak istotnych stref w aktualnym zakresie cenowym wykresu.";
            empty.classList.remove("hidden");
            tableEl.style.display = "none";
        } else {
            empty.classList.add("hidden");
            tableEl.style.display = "";
        }
    }
    if (countEl) countEl.textContent = filtered.length + " / " + relevant.length;
    tbody.innerHTML = "";
    filtered.forEach(function (item) {
        var z = item.zone, origIdx = item.index;
        var tr = document.createElement("tr");
        tr.setAttribute("data-orig", origIdx);
        tr.setAttribute("data-zone-key", zoneVisibilityKey(z));
        if (origIdx === highlightedZoneIndex) tr.classList.add("selected");
        if (!isZoneVisible(z)) tr.classList.add("zone-hidden-row");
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
            "<td>" + (Number.isFinite(current) ? distancePct(z.center_price, current) : "—") + "</td>" +
            "<td><button type=\"button\" class=\"btn-zone zone-visibility-btn " + (isZoneVisible(z) ? "is-visible" : "is-hidden") + "\" data-orig=\"" + origIdx + "\" aria-pressed=\"" + (isZoneVisible(z) ? "true" : "false") + "\" title=\"" + (isZoneVisible(z) ? "Ukryj ten poziom na wykresie" : "Pokaż ten poziom na wykresie") + "\">" + (isZoneVisible(z) ? "Ukryj" : "Pokaż") + "</button></td>";
        tbody.appendChild(tr);
    });
    tbody.querySelectorAll(".btn-zone").forEach(function (btn) {
        btn.addEventListener("click", function (e) {
            e.stopPropagation();
            toggleZoneVisibility(Number(btn.getAttribute("data-orig")));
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
        switchView(currentView);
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