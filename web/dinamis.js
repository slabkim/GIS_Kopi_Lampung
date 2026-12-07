// =====================================================================
// MODUL DINAMIS WebGIS Kopi Robusta Lampung
//  - Slider waktu (time-series curah hujan CHIRPS -> kesesuaian per tahun)
//  - Grafik tren multi-periode
//  - Input periode/data baru LIVE (CSV / tabel manual / skenario)
//  - Panel DSS (prioritas pengembangan per kabupaten)
//  - Arah utara, fallback identify tanpa server (hosting statis)
// Semua perhitungan dilakukan di browser -> bisa di-hosting statis.
// Metode identik dengan scripts/dinamis_02_build_grid.py
// =====================================================================
(() => {
  const BOBOT = { elev: 0.35, hujan: 0.35, tanah: 0.30 };
  const KELAS = {
    4: { kode: "S1", nama: "Sangat Sesuai", hex: "#15803d" },
    3: { kode: "S2", nama: "Cukup Sesuai", hex: "#84cc16" },
    2: { kode: "S3", nama: "Sesuai Marjinal", hex: "#eab308" },
    1: { kode: "N", nama: "Tidak Sesuai", hex: "#ef4444" },
  };
  // Klasifikasi curah hujan: interval sama 500 mm/tahun
  const HUJAN_KLAS = [
    { max: 1500, label: "< 1.500", hex: "#fef9c3" },
    { max: 2000, label: "1.500–2.000", hex: "#cffafe" },
    { max: 2500, label: "2.000–2.500", hex: "#7dd3fc" },
    { max: 3000, label: "2.500–3.000", hex: "#38bdf8" },
    { max: 3500, label: "3.000–3.500", hex: "#0369a1" },
    { max: Infinity, label: "≥ 3.500", hex: "#1e3a8a" },
  ];
  // Batas dalam mdpl untuk nilai bulat pada grid analisis.
  const ELEVASI_KLAS = [
    { max: 100, label: "< 100", hex: "#b8e3db" },
    { max: 300, label: "100–299", hex: "#64b8a5" },
    { max: 801, label: "300–800", hex: "#297866" },
    { max: 1001, label: "801–1.000", hex: "#eac487" },
    { max: 1201, label: "1.001–1.200", hex: "#c18550" },
    { max: Infinity, label: "> 1.200", hex: "#794435" },
  ];
  const TEKSTUR = {
    1: { label: "Liat", hex: "#88462c" },
    2: { label: "Liat berdebu", hex: "#af7295" },
    3: { label: "Liat berpasir", hex: "#de9754" },
    4: { label: "Lempung berliat", hex: "#c7ab75" },
    5: { label: "Lempung liat berdebu", hex: "#578890" },
    6: { label: "Lempung liat berpasir", hex: "#deaa85" },
    7: { label: "Lempung", hex: "#a5bd80" },
    8: { label: "Lempung berdebu", hex: "#7f95bc" },
    9: { label: "Debu", hex: "#9a92ad" },
    10: { label: "Lempung berpasir", hex: "#c7be93" },
    11: { label: "Pasir berlempung", hex: "#dabf68" },
    12: { label: "Pasir", hex: "#f0deaa" },
  };
  const LS_KEY = "kopi_lampung_periode_input_v1";
  const API_PERIODS = "/api/periods";

  let G = null;            // grid
  let periods = [];        // {year, type, sumber, rain, cls, score, prov, kab}
  let curIdx = 0;
  let useServerDB = false;
  let overlay = null, mode = "kelas", opacity = 0.75, playTimer = null;
  let gridLegend = [];
  let gridLegendTitle = "";
  let trendChart = null, kabChart = null;
  let climCell = null, climKab = null;

  const $ = (id) => document.getElementById(id);
  const fmt = (v, d = 0) => Number(v).toLocaleString("id-ID", { maximumFractionDigits: d, minimumFractionDigits: d });
  const shortName = (n) => n.replace("Kabupaten ", "").replace("Kota ", "Kota ");
  const normName = (n) => String(n).toLowerCase().replace(/kabupaten|kab\.|kab |kota/g, "").replace(/[^a-z]/g, "");

  const decode = (b64, Type) => {
    const bin = atob(b64);
    const u8 = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) u8[i] = bin.charCodeAt(i);
    return new Type(u8.buffer);
  };

  // ---------------- Algoritma kesesuaian ----------------
  const skorHujan = (r) => {
    if (r >= 1500 && r <= 2500) return 4;
    if ((r >= 1250 && r < 1500) || (r > 2500 && r <= 3000)) return 3;
    if ((r >= 1000 && r < 1250) || (r > 3000 && r <= 3500)) return 2;
    return 1;
  };
  const kelasDariSkor = (s) => (s >= 3.25 ? 4 : s >= 2.5 ? 3 : s >= 1.75 ? 2 : 1);

  const changeLabel = difference => {
    const rounded = Number(difference.toFixed(2));
    return `${rounded > 0 ? "+" : ""}${fmt(rounded, 2)} poin persentase`;
  };

  const computePeriod = (rain) => {
    const { width: W, height: H, kab, sdem, ssoil, row_ha, kab_names } = G;
    const n = W * H;
    const cls = new Uint8Array(n);
    const kabS = kab_names.map((name) => ({ name, total: 0, s: { 4: 0, 3: 0, 2: 0, 1: 0 }, rainSum: 0, scoreSum: 0, cnt: 0 }));
    const prov = { total: 0, s: { 4: 0, 3: 0, 2: 0, 1: 0 }, rainSum: 0, scoreSum: 0, cnt: 0 };
    for (let i = 0; i < n; i++) {
      const k = kab[i];
      if (!k) continue;
      const r = rain[i];
      const sc = BOBOT.elev * sdem[i] + BOBOT.hujan * skorHujan(r) + BOBOT.tanah * ssoil[i];
      const c = kelasDariSkor(sc);
      cls[i] = c;
      const ha = row_ha[(i / W) | 0];
      for (const o of [kabS[k - 1], prov]) {
        o.total += ha; o.s[c] += ha; o.rainSum += r; o.scoreSum += sc; o.cnt++;
      }
    }
    const fin = (o) => ({
      name: o.name, total: o.total,
      s1: o.s[4], s2: o.s[3], s3: o.s[2], n: o.s[1],
      s1p: o.total ? o.s[4] / o.total * 100 : 0,
      s2p: o.total ? o.s[3] / o.total * 100 : 0,
      s3p: o.total ? (o.s[2] / o.total) * 100 : 0,
      np: o.total ? (o.s[1] / o.total) * 100 : 0,
      ch: o.cnt ? o.rainSum / o.cnt : 0,
      skor: o.cnt ? o.scoreSum / o.cnt : 0,
    });
    return { cls, prov: fin(prov), kab: kabS.map(fin) };
  };

  // ---------------- Render raster ke peta ----------------
  const intervalColor = (value, bins) => bins.find(bin => value < bin.max)?.hex;
  const hexRgb = (h) => [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)];

  const renderOverlay = () => {
    const map = window.kopiMap;
    if (!map || !G) return;
    const p = periods[curIdx];
    const { width: W, height: H, kab } = G;
    const cv = document.createElement("canvas");
    cv.width = W; cv.height = H;
    const ctx = cv.getContext("2d");
    const img = ctx.createImageData(W, H);
    const d = img.data;
    const rgbCache = {};
    for (let i = 0; i < W * H; i++) {
      if (!kab[i]) continue;
      let hex;
      if (mode === "kelas") hex = KELAS[p.cls[i]].hex;
      else if (mode === "soil") hex = TEKSTUR[G.soil[i]]?.hex;
      else if (mode === "elev") hex = intervalColor(G.elev[i], ELEVASI_KLAS);
      else hex = intervalColor(p.rain[i], HUJAN_KLAS);
      if (!hex) continue;
      const rgb = rgbCache[hex] || (rgbCache[hex] = hexRgb(hex));
      d[i * 4] = rgb[0]; d[i * 4 + 1] = rgb[1]; d[i * 4 + 2] = rgb[2]; d[i * 4 + 3] = 255;
    }
    ctx.putImageData(img, 0, 0);
    const url = cv.toDataURL("image/png");
    const [minx, miny, maxx, maxy] = G.bounds;
    if (!overlay) {
      overlay = L.imageOverlay(url, [[miny, minx], [maxy, maxx]], { opacity, interactive: false, className: "dyn-raster" });
      if ($("chkDinamis").checked) overlay.addTo(map);
    } else {
      overlay.setUrl(url);
    }
    const legends = {
      kelas: [`Kesesuaian ${p.year} (1 km)`, [4, 3, 2, 1].map(c => ({
        hex: KELAS[c].hex, label: `${KELAS[c].kode} - ${KELAS[c].nama}`
      }))],
      soil: ["Tekstur tanah", Object.values(TEKSTUR)],
      elev: ["Ketinggian (mdpl)", ELEVASI_KLAS],
      hujan: [`Curah hujan ${p.year} (mm/tahun)`, HUJAN_KLAS],
    };
    const [title, bins] = legends[mode];
    gridLegendTitle = title;
    gridLegend = bins.filter(bin => rgbCache[bin.hex]);
    refreshGridLegend();
  };

  const refreshGridLegend = () => {
    const visible = window.kopiMap.hasLayer(overlay);
    $("soilLayer").checked = visible && mode === "soil";
    window.kopiSetLayerLegend("legendGrid", gridLegendTitle, visible ? gridLegend : []);
  };

  // ---------------- Panel waktu, legenda, metrik ----------------
  const updatePanel = () => {
    const p = periods[curIdx];
    $("dynYearLabel").innerText = p.year;
    $("dynYearBadge").innerText = p.type === "input" ? "Data tambahan" : "Data CHIRPS";
    $("dynYearBadge").dataset.source = p.type;
    $("dynSlider").max = periods.length - 1;
    $("dynSlider").value = curIdx;
    $("dynTicks").innerHTML = periods.map((q, i) =>
      `<span class="${i === curIdx ? "font-bold text-emerald-700" : ""} ${q.type === "input" ? "text-fuchsia-600" : ""}">${q.year}</span>`).join("");
    $("dynStatCH").innerText = `${fmt(p.prov.ch)} mm`;
    const prev = periods[curIdx - 1];
    for (const key of ["s1", "s2"]) {
      const code = key.toUpperCase();
      const pct = key + "p";
      $("dynStat" + code).innerText = `${fmt(p.prov[pct], 2)}%`;
      $("dynArea" + code).innerText = `${fmt(p.prov[key])} ha`;
      $("dynDelta" + code).innerText = prev
        ? `${changeLabel(p.prov[pct] - prev.prov[pct])} dari ${prev.year}`
        : "Tahun pertama";
    }
    updateTrendHighlight();
    renderDSS();
    renderKabTrend();
  };

  const setPeriod = (i) => {
    curIdx = Math.max(0, Math.min(periods.length - 1, i));
    renderOverlay();
    updatePanel();
  };

  // ---------------- Grafik tren ----------------
  const renderTrend = () => {
    const ctx = $("chartTren");
    if (!ctx || !window.Chart) return;
    const labels = periods.map((p) => (p.type === "input" ? `${p.year}*` : `${p.year}`));
    const data = {
      labels,
      datasets: [
        { label: "S1 (%)", data: periods.map(p => +p.prov.s1p.toFixed(2)), borderColor: "#15803d", backgroundColor: "#15803d", tension: 0.25, yAxisID: "y" },
        { label: "S2 (%)", data: periods.map(p => +p.prov.s2p.toFixed(2)), borderColor: "#84cc16", backgroundColor: "#84cc16", tension: 0.25, yAxisID: "y" },
        { label: "S3 (%)", data: periods.map((p) => +p.prov.s3p.toFixed(2)), borderColor: "#eab308", backgroundColor: "#eab308", tension: 0.25, yAxisID: "y" },
        { label: "N (%)", data: periods.map((p) => +p.prov.np.toFixed(2)), borderColor: "#ef4444", backgroundColor: "#ef4444", tension: 0.25, yAxisID: "y" },
        { label: "Rata-rata hujan (mm)", data: periods.map((p) => Math.round(p.prov.ch)), borderColor: "#0284c7", backgroundColor: "#0284c7", borderDash: [5, 4], tension: 0.25, yAxisID: "y2" },
      ],
    };
    if (trendChart) { trendChart.data = data; trendChart.update(); return; }
    trendChart = new Chart(ctx, {
      type: "line", data,
      options: {
        responsive: true, maintainAspectRatio: false, interaction: { mode: "index", intersect: false },
        onClick: (e, els) => { if (els.length) setPeriod(els[0].index); },
        scales: {
          y: { min: 0, max: 100, title: { display: true, text: "% luas Lampung", font: { size: 9 } }, ticks: { font: { size: 9 } } },
          y2: { position: "right", grid: { drawOnChartArea: false }, title: { display: true, text: "mm/tahun", font: { size: 9 } }, ticks: { font: { size: 9 } } },
          x: { ticks: { font: { size: 9 } } },
        },
        plugins: { legend: { labels: { boxWidth: 10, font: { size: 9 } } } },
      },
    });
  };
  const updateTrendHighlight = () => {
    if (!trendChart) return;
    trendChart.data.datasets.forEach((ds) => {
      ds.pointRadius = periods.map((p, i) => (i === curIdx ? 6 : 3));
      ds.pointStyle = periods.map((p) => (p.type === "input" ? "rectRot" : "circle"));
    });
    trendChart.update("none");
  };

  const renderKabTrend = () => {
    const sel = $("dynKabSelect");
    if (!sel || !window.Chart) return;
    const ki = +sel.value;
    const ctx = $("chartKabTren");
    const labels = periods.map((p) => (p.type === "input" ? `${p.year}*` : `${p.year}`));
    const data = {
      labels,
      datasets: [
        { type: "bar", label: "S1 (%)", data: periods.map(p => +p.kab[ki].s1p.toFixed(2)), borderColor: "#15803d", backgroundColor: "#15803d", borderWidth: periods.map((_, i) => i === curIdx ? 2 : 0), yAxisID: "y" },
        { type: "bar", label: "S2 (%)", data: periods.map(p => +p.kab[ki].s2p.toFixed(2)), borderColor: "#84cc16", backgroundColor: "#84cc16", borderWidth: periods.map((_, i) => i === curIdx ? 2 : 0), yAxisID: "y" },
        { type: "line", label: "Hujan (mm)", data: periods.map((p) => Math.round(p.kab[ki].ch)), borderColor: "#0284c7", backgroundColor: "#0284c7", yAxisID: "y2", tension: 0.25 },
      ],
    };
    if (kabChart) { kabChart.data = data; kabChart.update("none"); return; }
    kabChart = new Chart(ctx, {
      data,
      options: {
        responsive: true, maintainAspectRatio: false,
        scales: {
          y: { min: 0, max: 100, ticks: { font: { size: 9 } } },
          y2: { position: "right", grid: { drawOnChartArea: false }, ticks: { font: { size: 9 } } },
          x: { ticks: { font: { size: 9 } } },
        },
        plugins: { legend: { labels: { boxWidth: 10, font: { size: 9 } } } },
      },
    });
  };

  // ---------------- DSS ----------------
  const prioritas = [
    { tingkat: 1, minS1: 50, css: "priority-high", saran: "Prioritaskan perluasan kebun, peremajaan tanaman, dan bantuan bibit unggul." },
    { tingkat: 2, minS1: 20, css: "priority-medium", saran: "Perbaiki kebun yang ada dengan naungan, saluran air, dan pupuk organik." },
    { tingkat: 3, minS1: 0, css: "priority-low", saran: "Pertimbangkan tanaman lain yang lebih sesuai." },
  ];

  const initDSS = () => {
    $("priorityKey").innerHTML = prioritas.map((tier, i) => {
      const upper = prioritas[i - 1]?.minS1;
      const range = upper === undefined ? `≥ ${tier.minS1}%`
        : tier.minS1 ? `${tier.minS1}–<${upper}%` : `< ${upper}%`;
      return `<li><span>Prioritas ${tier.tingkat}</span><strong>${range}</strong></li>`;
    }).join("");
    $("dssBody").addEventListener("click", event => {
      const disclosure = event.target.closest(".priority-badge");
      if (disclosure) {
        const detail = $(disclosure.getAttribute("aria-controls"));
        detail.hidden = !detail.hidden;
        disclosure.setAttribute("aria-expanded", String(!detail.hidden));
        return;
      }
      const row = event.target.closest("tr[data-name]");
      if (row && window.kopiMap) {
        const sel = $("districtSelect");
        sel.value = row.dataset.name;
        sel.dispatchEvent(new Event("change"));
      }
    });
  };

  const renderDSS = () => {
    const body = $("dssBody");
    if (!body) return;
    const p = periods[curIdx];
    $("dssYear").innerText = p.year;
    const open = new Set(Array.from(body.querySelectorAll("tr[id]:not([hidden])"), row => row.id));
    const ranked = p.kab.map((region, i) => ({ ...region, i }))
      .sort((a, b) => b.s1p - a.s1p || b.skor - a.skor);
    body.innerHTML = ranked.map((r, rank) => {
      const tier = prioritas.find(t => r.s1p >= t.minS1);
      const id = `priority-detail-${r.i}`;
      const series = periods.map(q => q.kab[r.i].s1p);
      const min = Math.min(...series), max = Math.max(...series);
      const previous = periods[curIdx - 1];
      return `<tr data-name="${r.name}" class="priority-row">
        <th scope="row"><button type="button" class="priority-region" aria-label="Lihat ${r.name} di peta" ${window.kopiMap ? "" : "disabled"}>
          <span class="rank-number">${rank + 1}</span><span>${shortName(r.name)}</span></button></th>
        <td class="priority-share"><b>${fmt(r.s1p, 2)}%</b><span aria-hidden="true"><i style="width:${r.s1p}%"></i></span></td>
        <td><button type="button" class="priority-badge ${tier.css}" aria-expanded="${open.has(id)}" aria-controls="${id}"
          aria-label="Prioritas ${tier.tingkat}, rincian ${r.name}" title="Rincian ${r.name}"><span>${tier.tingkat}</span></button></td>
      </tr>
      <tr id="${id}" class="priority-detail" ${open.has(id) ? "" : "hidden"}><td colspan="3">
        <dl>${["s1p", "s2p"].map((key, index) => `<div><dt>${index ? "S2 · Cukup sesuai" : "S1 · Sangat sesuai"}</dt>
          <dd><b>${fmt(r[key], 2)}%</b><small>${previous ? `${changeLabel(r[key] - previous.kab[r.i][key])} dari ${previous.year}` : "Tahun pertama"}</small></dd></div>`).join("")}</dl>
        <p><b>Rekomendasi</b> ${tier.saran}</p>
        <small>Rentang S1 lintas tahun ${fmt(min, 2)}–${fmt(max, 2)}% (${max - min < 10 ? "stabil" : "berubah-ubah"}).</small>
      </td></tr>`;
    }).join("");
  };

  // ---------------- Input periode baru ----------------
  const latestBaseline = () => periods.filter((p) => p.type === "baseline").slice(-1)[0];

  const buildRainFromKab = (kabVals) => {
    // CH_baru(sel) = CH_klimatologi(sel) x [CH_input(kab) / CH_klimatologi(kab)]
    const n = G.width * G.height;
    const out = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      const k = G.kab[i];
      if (!k) continue;
      const v = kabVals[k - 1];
      out[i] = v > 0 ? climCell[i] * (v / climKab[k - 1]) : climCell[i];
    }
    return out;
  };
  const buildRainScenario = (pct) => {
    const base = latestBaseline().rain;
    const out = new Float32Array(base.length);
    for (let i = 0; i < base.length; i++) out[i] = base[i] * (1 + pct / 100);
    return out;
  };

  const roundNum = (v, d = 2) => Number(Number(v).toFixed(d));

  const formatStatsForApi = (o) => ({
    ch: roundNum(o.ch, 2),
    s1: roundNum(o.s1, 2), s1p: roundNum(o.s1p, 2),
    s2: roundNum(o.s2, 2), s2p: roundNum(o.s2p, 2),
    s3: roundNum(o.s3, 2), s3p: roundNum(o.s3p, 2),
    n: roundNum(o.n, 2), np: roundNum(o.np, 2),
    skor: roundNum(o.skor, 3),
  });

  const updateStorageNote = () => {
    const note = $("dynStorageNote");
    if (!note) return;
    if (useServerDB) {
      note.textContent = "Data tambahan tersimpan permanen di database MySQL server.";
      note.className = "font-semibold text-emerald-700";
    } else {
      note.textContent = "Database server belum aktif; data tambahan sementara tersimpan di browser ini.";
      note.className = "font-medium text-amber-700";
    }
  };

  const fetchServerPeriods = async () => {
    try {
      const resp = await fetch(API_PERIODS, { headers: { Accept: "application/json" } });
      if (!resp.ok) return { ok: false };
      const data = await resp.json();
      if (data && data.ok && Array.isArray(data.periods)) {
        return { ok: true, periods: data.periods };
      }
      return { ok: false };
    } catch {
      return { ok: false };
    }
  };

  const savePeriodToServer = async (rec, res) => {
    const body = {
      year: rec.year,
      metode: rec.metode,
      sumber: rec.sumber,
      pct: rec.metode === "skenario" ? rec.pct : null,
      kab: rec.metode === "kabupaten" ? rec.kab : null,
      prov: formatStatsForApi(res.prov),
      kab_stats: res.kab.map(formatStatsForApi),
    };
    const resp = await fetch(API_PERIODS, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok || !data.ok) {
      throw new Error(data.msg || `Server menolak penyimpanan (HTTP ${resp.status}).`);
    }
    return data;
  };

  const deletePeriodFromServer = async (year = null) => {
    const url = year === null ? API_PERIODS : `${API_PERIODS}/${encodeURIComponent(year)}`;
    const resp = await fetch(url, { method: "DELETE" });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok || !data.ok) {
      throw new Error(data.msg || `Gagal menghapus data di server (HTTP ${resp.status}).`);
    }
    return data;
  };

  const addPeriod = (rec, { save = true, jump = true, precomputed = null } = {}) => {
    const rain = precomputed ? precomputed.rain : (
      rec.metode === "skenario" ? buildRainScenario(rec.pct) : buildRainFromKab(rec.kab)
    );
    const res = precomputed ? precomputed.res : computePeriod(rain);
    // ganti jika tahun sama sudah ada sebagai input
    periods = periods.filter((p) => !(p.type === "input" && p.year === rec.year));
    if (periods.some((p) => p.year === rec.year && p.type === "baseline")) {
      alert(`Tahun ${rec.year} sudah memiliki data CHIRPS. Pilih tahun lain.`);
      return false;
    }
    periods.push({ year: rec.year, type: "input", sumber: rec.sumber, rec, rain, ...res });
    periods.sort((a, b) => a.year - b.year);
    if (save && !useServerDB) saveInputs();
    renderTrend();
    renderInputList();
    if (jump) setPeriod(periods.findIndex((p) => p.year === rec.year && p.type === "input"));
    return true;
  };

  const saveInputs = () => {
    const recs = periods.filter((p) => p.type === "input").map((p) => p.rec);
    try { localStorage.setItem(LS_KEY, JSON.stringify(recs)); } catch (e) { /* ignore */ }
  };
  const loadInputs = () => {
    try { return JSON.parse(localStorage.getItem(LS_KEY) || "[]"); } catch (e) { return []; }
  };

  const renderInputList = () => {
    const el = $("dynInputList");
    const ins = periods.filter((p) => p.type === "input");
    el.innerHTML = ins.length ? ins.map((p) => `
      <div class="flex items-center justify-between bg-fuchsia-50 border border-fuchsia-200 rounded px-2 py-1">
        <span><b class="text-fuchsia-800">${p.year}</b> <span class="text-[9px] text-slate-500">${p.sumber}</span></span>
        <span class="flex gap-1">
          <button class="text-[9px] px-1.5 py-0.5 bg-white border rounded hover:bg-slate-50" data-show="${p.year}">Lihat</button>
          <button class="text-[9px] px-1.5 py-0.5 bg-red-50 text-red-700 border border-red-200 rounded hover:bg-red-100" data-del="${p.year}">Hapus</button>
        </span>
      </div>`).join("") : `<p class="text-[10px] text-slate-400 italic">Belum ada tahun tambahan.</p>`;
    el.querySelectorAll("[data-del]").forEach((b) => b.addEventListener("click", async () => {
      const y = +b.dataset.del;
      if (useServerDB) {
        b.disabled = true;
        try {
          await deletePeriodFromServer(y);
        } catch (err) {
          b.disabled = false;
          alert(err.message);
          return;
        }
      }
      periods = periods.filter((p) => !(p.type === "input" && p.year === y));
      if (!useServerDB) saveInputs();
      renderTrend(); renderInputList(); setPeriod(Math.min(curIdx, periods.length - 1));
      if (useServerDB) flash(`Data ${y} dihapus dari database MySQL.`);
    }));
    el.querySelectorAll("[data-show]").forEach((b) => b.addEventListener("click", () => {
      setPeriod(periods.findIndex((p) => p.type === "input" && p.year === +b.dataset.show));
    }));
  };

  const parseCSV = (text) => {
    const lines = text.replace(/\r/g, "").split("\n").filter((l) => l.trim());
    const sep = lines[0].includes(";") ? ";" : ",";
    const vals = new Array(G.kab_names.length).fill(0);
    let matched = 0;
    lines.slice(1).forEach((l) => {
      const cols = l.split(sep);
      const nm = normName(cols[0]);
      const v = parseFloat(String(cols[1]).replace(",", "."));
      const idx = G.kab_names.findIndex((k) => normName(k) === nm);
      if (idx >= 0 && v > 0) { vals[idx] = v; matched++; }
    });
    return { vals, matched };
  };

  const fillManualTable = (vals) => {
    $("dynManualBody").innerHTML = G.kab_names.map((n, i) => `
      <tr><td class="p-1 text-[10px]">${shortName(n)}</td>
      <td class="p-1 text-right text-[10px] text-slate-400">${fmt(climKab[i])}</td>
      <td class="p-1"><input type="number" step="10" min="0" data-k="${i}" value="${Math.round(vals[i])}"
        class="w-20 text-right text-[10px] border border-slate-300 rounded px-1 py-0.5 focus:ring-1 focus:ring-fuchsia-500 focus:outline-none"></td></tr>`).join("");
  };

  const initInputForm = () => {
    const nextYear = Math.max(...periods.map((p) => p.year)) + 1;
    $("dynInYear").value = nextYear;
    fillManualTable(latestBaseline().kab.map((k) => k.ch));

    document.querySelectorAll("input[name=dynMetode]").forEach((r) => r.addEventListener("change", () => {
      const m = document.querySelector("input[name=dynMetode]:checked").value;
      $("dynBox_csv").classList.toggle("hidden", m !== "csv");
      $("dynBox_skenario").classList.toggle("hidden", m !== "skenario");
      $("dynBox_manual").classList.toggle("hidden", m === "skenario");
    }));
    $("dynPct").addEventListener("input", (e) => { $("dynPctVal").innerText = `${e.target.value > 0 ? "+" : ""}${e.target.value}%`; });

    $("dynCsvFile").addEventListener("change", async (e) => {
      const f = e.target.files[0];
      if (!f) return;
      const txt = await f.text();
      const { vals, matched } = parseCSV(txt);
      $("dynCsvInfo").innerHTML = `<b>${matched}/${G.kab_names.length}</b> daerah cocok dengan data di <i>${f.name}</i>. Periksa atau ubah nilainya di tabel.`;
      const base = latestBaseline().kab.map((k) => k.ch);
      fillManualTable(vals.map((v, i) => v || base[i]));
      $("dynCsvFile").dataset.loaded = "1";
      const m = f.name.match(/(20\d\d)/);
      if (m) $("dynInYear").value = m[1];
    });

    $("dynBtnSubmit").addEventListener("click", async () => {
      const btn = $("dynBtnSubmit");
      const year = parseInt($("dynInYear").value, 10);
      if (!(year >= 1981 && year <= 2100)) { alert("Masukkan tahun antara 1981 dan 2100."); return; }
      if (periods.some((p) => p.year === year && p.type === "baseline")) {
        alert(`Tahun ${year} sudah memiliki data CHIRPS. Pilih tahun lain.`);
        return;
      }
      const m = document.querySelector("input[name=dynMetode]:checked").value;
      let rec;
      if (m === "skenario") {
        const pct = +$("dynPct").value;
        rec = { year, metode: "skenario", pct, sumber: `Skenario hujan ${pct > 0 ? "+" : ""}${pct}% dari ${latestBaseline().year}` };
      } else {
        if (m === "csv" && !$("dynCsvFile").dataset.loaded) { alert("Pilih berkas CSV sebelum menghitung."); return; }
        const kab = new Array(G.kab_names.length).fill(0);
        $("dynManualBody").querySelectorAll("input").forEach((inp) => { kab[+inp.dataset.k] = parseFloat(inp.value) || 0; });
        rec = { year, metode: "kabupaten", kab, sumber: m === "csv" ? "CSV per daerah" : "Diisi lewat tabel" };
      }

      const rain = rec.metode === "skenario" ? buildRainScenario(rec.pct) : buildRainFromKab(rec.kab);
      const res = computePeriod(rain);

      if (useServerDB) {
        const prevText = btn.textContent;
        btn.disabled = true;
        btn.textContent = "Menyimpan…";
        try {
          await savePeriodToServer(rec, res);
        } catch (err) {
          alert(`Gagal menyimpan ke database MySQL: ${err.message}`);
          return;
        } finally {
          btn.disabled = false;
          btn.textContent = prevText;
        }
      }

      if (addPeriod(rec, { save: !useServerDB, jump: true, precomputed: { rain, res } })) {
        $("dynInYear").value = Math.max(...periods.map((p) => p.year)) + 1;
        if (!$("chkDinamis").checked) { $("chkDinamis").checked = true; $("chkDinamis").dispatchEvent(new Event("change")); }
        flash(useServerDB
          ? `Data ${year} tersimpan ke database MySQL. Peta, grafik, dan prioritas sudah diperbarui.`
          : `Data ${year} ditambahkan di browser. Peta, grafik, dan prioritas sudah diperbarui.`);
      }
    });

    $("dynBtnReset").addEventListener("click", async () => {
      const msg = useServerDB
        ? "Hapus semua tahun tambahan dari database MySQL server? Data CHIRPS bawaan tetap tersedia."
        : "Hapus semua tahun yang Anda tambahkan di browser ini? Data CHIRPS tetap tersedia.";
      if (!confirm(msg)) return;
      if (useServerDB) {
        try {
          await deletePeriodFromServer(null);
        } catch (err) {
          alert(err.message);
          return;
        }
      }
      periods = periods.filter((p) => p.type === "baseline");
      if (!useServerDB) saveInputs();
      renderTrend(); renderInputList(); setPeriod(periods.length - 1);
      if (useServerDB) flash("Semua data tambahan dihapus dari database MySQL.");
    });
  };

  const flash = (msg) => {
    const el = $("dynToast");
    el.innerText = msg;
    el.classList.remove("hidden");
    clearTimeout(el._t);
    el._t = setTimeout(() => el.classList.add("hidden"), 3500);
  };

  // ---------------- Identify (fallback tanpa server) ----------------
  const cellAt = (lat, lon) => {
    if (!G) return -1;
    const [minx, , , maxy] = G.bounds;
    const c = Math.floor((lon - minx) / G.info.cell_deg);
    const r = Math.floor((maxy - lat) / G.info.cell_deg);
    if (c < 0 || r < 0 || c >= G.width || r >= G.height) return -1;
    const i = r * G.width + c;
    return G.kab[i] ? i : -1;
  };
  window.kopiDynInfo = (lat, lon) => {
    const i = cellAt(lat, lon);
    if (i < 0) return null;
    const p = periods[curIdx];
    return { year: p.year, type: p.type, rain: Math.round(p.rain[i]), kelas: KELAS[p.cls[i]] };
  };
  window.kopiIdentifyGrid = (lat, lon) => {
    const i = cellAt(lat, lon);
    if (i < 0) return { valid: false, msg: "Titik berada di luar wilayah daratan Provinsi Lampung." };
    const p = periods[curIdx];
    const r = p.rain[i];
    const sc = BOBOT.elev * G.sdem[i] + BOBOT.hujan * skorHujan(r) + BOBOT.tanah * G.ssoil[i];
    const k = KELAS[kelasDariSkor(sc)];
    return {
      valid: true, lat, lon, kabupaten: G.kab_names[G.kab[i] - 1],
      elevasi_mdpl: G.elev[i], curah_hujan_mm: Math.round(r), tekstur_tanah: TEKSTUR[G.soil[i]]?.label || "-",
      resolusi: "1 km",
      skor_mce: sc.toFixed(2), kelas_kesesuaian: `${k.kode} - ${k.nama}`, warna_hex: k.hex,
      rekomendasi: `Nilai grid 1 km tahun ${p.year} (${p.type === "input" ? "data input" : "CHIRPS"}).`,
    };
  };

  // ---------------- Arah utara ----------------
  const addNorthArrow = (map) => {
    const North = L.Control.extend({
      options: { position: "topleft" },
      onAdd: () => {
        const d = L.DomUtil.create("div", "leaflet-bar");
        d.style.cssText = "background:#fff;padding:3px 5px;text-align:center;line-height:1";
        d.title = "Arah Utara";
        d.innerHTML = `<svg width="22" height="30" viewBox="0 0 22 30"><polygon points="11,2 18,22 11,17" fill="#0f172a"/><polygon points="11,2 4,22 11,17" fill="#fff" stroke="#0f172a" stroke-width="1"/><text x="11" y="29.5" text-anchor="middle" font-size="8" font-weight="bold" font-family="sans-serif">U</text></svg>`;
        return d;
      },
    });
    map.addControl(new North());
  };

  // ---------------- Init ----------------
  const init = async () => {
    const map = window.kopiMap;
    if (map) addNorthArrow(map);
    try {
      const resp = await fetch("data/dinamis/grid_kopi.json");
      const g = await resp.json();
      G = {
        ...g,
        kab: decode(g.layers.kab, Uint8Array), sdem: decode(g.layers.sdem, Uint8Array),
        ssoil: decode(g.layers.ssoil, Uint8Array), soil: decode(g.layers.soil, Uint8Array),
        elev: decode(g.layers.elev, Int16Array),
      };
      const soilCodes = new Set();
      G.soil.forEach((code, i) => { if (G.kab[i] && TEKSTUR[code]) soilCodes.add(code); });
      $("soilClasses").innerHTML = [...soilCodes].sort((a, b) => a - b).map(code => {
        const { label, hex } = TEKSTUR[code];
        return `<li><i aria-hidden="true" style="background:${hex}"></i>${label}</li>`;
      }).join("");
      const n = G.width * G.height;
      // baseline (data riil CHIRPS)
      g.years.forEach((y) => {
        const rain = decode(g.rain[String(y)], Uint16Array);
        periods.push({ year: y, type: "baseline", sumber: "CHIRPS v2.0", rain, ...computePeriod(rain) });
      });
      // klimatologi (rata-rata baseline)
      climCell = new Float32Array(n);
      periods.forEach((p) => { for (let i = 0; i < n; i++) climCell[i] += p.rain[i] / periods.length; });
      const sum = new Float64Array(G.kab_names.length), cnt = new Float64Array(G.kab_names.length);
      for (let i = 0; i < n; i++) if (G.kab[i]) { sum[G.kab[i] - 1] += climCell[i]; cnt[G.kab[i] - 1]++; }
      climKab = Array.from(sum, (s, i) => s / cnt[i]);
      $("dynClimInfo").innerText = `${g.years[0]}–${g.years[g.years.length - 1]}`;

      // dropdown kabupaten tren
      $("dynKabSelect").innerHTML = G.kab_names.map((n2, i) => `<option value="${i}">${n2}</option>`).join("");
      $("dynKabSelect").addEventListener("change", renderKabTrend);

      initDSS();
      // muat periode input tersimpan: utamakan database MySQL server, fallback ke browser
      const remote = await fetchServerPeriods();
      if (remote.ok) {
        useServerDB = true;
        remote.periods.forEach((rec) => addPeriod(rec, { save: false, jump: false }));
      } else {
        useServerDB = false;
        loadInputs().forEach((rec) => addPeriod(rec, { save: false, jump: false }));
      }
      updateStorageNote();
      curIdx = periods.findIndex((p) => p.year === g.years[g.years.length - 1]);

      renderTrend();
      renderInputList();
      initInputForm();
      setPeriod(curIdx);

      // kontrol
      $("dynSlider").addEventListener("input", (e) => setPeriod(+e.target.value));
      $("dynPrev").addEventListener("click", () => setPeriod(curIdx - 1));
      $("dynNext").addEventListener("click", () => setPeriod(curIdx + 1));
      $("dynPlay").addEventListener("click", () => {
        if (playTimer) { clearInterval(playTimer); playTimer = null; $("dynPlay").innerText = "▶"; return; }
        $("dynPlay").innerText = "❚❚";
        if (curIdx >= periods.length - 1) setPeriod(0);
        playTimer = setInterval(() => {
          if (curIdx >= periods.length - 1) { clearInterval(playTimer); playTimer = null; $("dynPlay").innerText = "▶"; return; }
          setPeriod(curIdx + 1);
        }, 1300);
      });
      if (!map) return;
      const gridToggle = $("chkDinamis");
      const staticToggle = $("chkSuitability");
      $("dynMode").replaceChildren(...Array.from($("landMode").options, option => option.cloneNode(true)));
      let beforeSoil;
      const setMode = (value, showGrid = true, showStatic = false) => {
        if (value === "soil" && (mode !== "soil" || !gridToggle.checked)) {
          beforeSoil = { mode, grid: gridToggle.checked, reference: staticToggle.checked };
        }
        mode = value;
        $("landMode").value = $("dynMode").value = mode;
        if (staticToggle.checked !== showStatic) staticToggle.click();
        if (gridToggle.checked !== showGrid) gridToggle.click();
        renderOverlay();
      };
      for (const select of [$("dynMode"), $("landMode")]) {
        select.disabled = false;
        select.addEventListener("change", () => setMode(select.value));
      }
      $("soilLayer").disabled = false;
      $("soilLayer").addEventListener("change", e => {
        if (e.target.checked) setMode("soil");
        else if (beforeSoil) setMode(beforeSoil.mode, beforeSoil.grid, beforeSoil.reference);
        else gridToggle.click();
      });
      $("chkDinamis").addEventListener("change", (e) => {
        if (e.target.checked) overlay.addTo(map); else map.removeLayer(overlay);
        $("dynPanel").classList.toggle("opacity-50", !e.target.checked);
        refreshGridLegend();
      });
      $("sliderOpacity").addEventListener("input", (e) => { opacity = e.target.value / 100; if (overlay) overlay.setOpacity(opacity); });

      // tampilkan layer dinamis sebagai default, sembunyikan poligon statis agar tidak bertumpuk
      const chkS = $("chkSuitability");
      if (chkS && chkS.checked) { chkS.checked = false; chkS.dispatchEvent(new Event("change")); }
    } catch (err) {
      console.error("Gagal memuat modul dinamis:", err);
      $("dynYearLabel").innerText = "Data tahunan gagal dimuat";
    }
  };

  document.addEventListener("DOMContentLoaded", init);
})();
