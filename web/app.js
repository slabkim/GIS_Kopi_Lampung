// WebGIS Kesesuaian Lahan Kopi Robusta Provinsi Lampung
// Antigravity & Hermes Pair Programming Artifact

function initSidebar() {
  const sidebar = document.getElementById("analysis");
  const panel = document.getElementById("analysisPanel");
  const toggle = document.getElementById("sidebarToggle");
  const action = document.getElementById("sidebarAction");
  const tablist = sidebar.querySelector(".tabs");
  const btns = Array.from(tablist.querySelectorAll(".tab-btn"));
  const panes = document.querySelectorAll(".tab-pane");
  const mobile = window.matchMedia("(max-width: 760px)");
  const preference = "kopi.sidebar.desktop";
  let desktopOpen = true;
  let mobileOpen = false;
  try {
    desktopOpen = localStorage.getItem(preference) !== "collapsed";
  } catch { /* The panel also works when browser storage is unavailable. */ }

  const updateLayout = () => {
    const open = mobile.matches ? mobileOpen : desktopOpen;
    if (!open && (panel.contains(document.activeElement) ||
        (mobile.matches && tablist.contains(document.activeElement)))) {
      toggle.focus({ preventScroll: true });
    }
    panel.hidden = !open;
    tablist.hidden = mobile.matches && !open;
    document.body.classList.toggle("sidebar-collapsed", !open);
    toggle.setAttribute("aria-expanded", String(open));
    action.textContent = open ? "Tutup panel analisis" : "Buka panel analisis";
    tablist.setAttribute("aria-orientation", mobile.matches ? "horizontal" : "vertical");
  };

  const setOpen = (open) => {
    if (mobile.matches) {
      mobileOpen = open;
    } else {
      desktopOpen = open;
      try {
        localStorage.setItem(preference, open ? "expanded" : "collapsed");
      } catch { /* Keep the preference for the current page. */ }
    }
    updateLayout();
  };

  toggle.addEventListener("click", () => setOpen(panel.hidden));
  sidebar.addEventListener("keydown", event => {
    if (event.key === "Escape" && !panel.hidden && !event.defaultPrevented) {
      setOpen(false);
      toggle.focus();
    }
  });
  mobile.addEventListener("change", updateLayout);
  updateLayout();

  btns.forEach((btn, index) => {
    btn.addEventListener("keydown", event => {
      const destinations = {
        [mobile.matches ? "ArrowRight" : "ArrowDown"]: (index + 1) % btns.length,
        [mobile.matches ? "ArrowLeft" : "ArrowUp"]: (index - 1 + btns.length) % btns.length,
        Home: 0,
        End: btns.length - 1
      };
      if (!(event.key in destinations)) return;
      event.preventDefault();
      const next = btns[destinations[event.key]];
      next.focus();
      next.click();
    });
    btn.addEventListener("click", () => {
      const target = btn.dataset.tab;
      if (panel.hidden) setOpen(true);
      btns.forEach(b => {
        const selected = b === btn;
        b.setAttribute("aria-selected", String(selected));
        b.tabIndex = selected ? 0 : -1;
      });
      panes.forEach(p => p.classList.toggle("hidden", p.id !== target));
      const content = mobile.matches ? panel : sidebar.querySelector(".analysis-scroll");
      const selected = document.getElementById(target);
      content.scrollTop += selected.getBoundingClientRect().top -
        content.getBoundingClientRect().top - 16;
    });
  });
}

// The script is loaded after the sidebar markup. Map dependencies load separately.
initSidebar();

document.addEventListener("DOMContentLoaded", () => {
  // Global State
  let map, adminLayer, suitabilityLayer, highlightGroup;
  let stationsLayer, isohyetLayer, rainZonesLayer;
  let identifyMarker = null;
  let statsData = [];
  let kabGeoData = null;
  let suitabilityGeoData = null;
  let currentOpacity = 0.7;

  // Initialize Map
  const initMap = () => {
    map = L.map("map", {
      center: [-4.9, 105.1],
      zoom: 9,
      zoomControl: false,
      attributionControl: true
    });

    // Custom Zoom Control at Top Left
    L.control.zoom({ position: "topleft" }).addTo(map);

    // Add Scale Bar
    L.control.scale({ metric: true, imperial: false, position: "bottomleft" }).addTo(map);

    // Dedicated FeatureGroup for Highlighting Selected District Boundary
    highlightGroup = L.featureGroup().addTo(map);

    // Basemaps dictionary (Free open tiles without API keys/watermarks)
    const basemaps = {
      esriLight: L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}", {
        attribution: 'Tiles &copy; Esri &mdash; Esri, DeLorme, NAVTEQ',
        maxZoom: 16
      }),
      osm: L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: '&copy; OpenStreetMap contributors',
        maxZoom: 19
      }),
      satellite: L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", {
        attribution: 'Tiles &copy; Esri, Earthstar Geographics',
        maxZoom: 18
      }),
      topo: L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}", {
        attribution: 'Tiles &copy; Esri, USGS, FAO',
        maxZoom: 18
      })
    };

    // Default basemap: Clean Esri Light Gray
    basemaps.esriLight.addTo(map);

    // Basemap selector event
    document.getElementById("basemapSelect").addEventListener("change", (e) => {
      Object.values(basemaps).forEach(layer => map.removeLayer(layer));
      const selected = basemaps[e.target.value] || basemaps.esriLight;
      selected.addTo(map);
      selected.bringToBack();
    });

    // Ekspos peta untuk modul dinamis (dinamis.js)
    window.kopiMap = map;

    // Global Map Click -> Identify Point Coordinates (DEM & Iklim Eksak)
    map.on("click", (e) => {
      identifyPoint(e.latlng.lat, e.latlng.lng);
    });

    return map;
  };

  // Color mapping for suitability
  const getColor = (kode) => {
    switch (kode) {
      case 4: return "#15803d"; // S1 Dark Green
      case 3: return "#84cc16"; // S2 Lime Green
      case 2: return "#eab308"; // S3 Yellow
      case 1: return "#ef4444"; // N Red
      default: return "#94a3b8";
    }
  };

  const getLabel = (kode) => {
    switch (kode) {
      case 4: return "S1 - Sangat Sesuai";
      case 3: return "S2 - Cukup Sesuai";
      case 2: return "S3 - Sesuai Marjinal";
      case 1: return "N - Tidak Sesuai";
      default: return "Tidak Diketahui";
    }
  };

  const getDesc = (kode) => {
    switch (kode) {
      case 4: return "Ketinggian, hujan, dan tanahnya sangat sesuai untuk robusta.";
      case 3: return "Lahan cukup sesuai untuk robusta. Atur naungan dan jaga agar air dapat mengalir.";
      case 2: return "Lahan memiliki kendala, seperti ketinggian di bawah 100 mdpl atau tanah liat berat. Perlu bahan organik dan perbaikan kondisi lahan.";
      case 1: return "Ketinggian atau curah hujan di lokasi ini tidak mendukung budidaya robusta.";
      default: return "";
    }
  };

  // Point Identify Tool (Data lahan di titik ini Titik)
  const identifyPoint = async (lat, lon) => {
    // 1. Create or move inspection pin marker
    const pinIcon = L.divIcon({
      className: "identify-pin-icon",
      html: `
        <div class="relative flex items-center justify-center">
          <div class="w-5 h-5 rounded-full bg-emerald-500 border-2 border-white shadow-lg animate-ping absolute opacity-75"></div>
          <div class="w-4 h-4 rounded-full bg-emerald-700 border-2 border-white shadow-lg flex items-center justify-center relative z-10">
            <span class="w-1.5 h-1.5 rounded-full bg-white"></span>
          </div>
        </div>
      `,
      iconSize: [20, 20],
      iconAnchor: [10, 10]
    });

    if (identifyMarker) {
      identifyMarker.setLatLng([lat, lon]);
    } else {
      identifyMarker = L.marker([lat, lon], { icon: pinIcon, zIndexOffset: 1000 }).addTo(map);
    }

    // Temporary loading popup
    const loadingHtml = `
      <div class="p-3 text-xs flex items-center gap-2 text-slate-700 font-sans">
        <span class="w-3.5 h-3.5 rounded-full border-2 border-emerald-600 border-t-transparent animate-spin inline-block"></span>
        <span>Memuat data lahan di titik ini…</span>
      </div>
    `;
    identifyMarker.bindPopup(loadingHtml, { offset: [0, -6] }).openPopup();

    try {
      let data;
      const showingCharacteristic = document.getElementById("chkDinamis").checked &&
        document.getElementById("landMode").value !== "kelas";
      if (showingCharacteristic && window.kopiIdentifyGrid) {
        data = window.kopiIdentifyGrid(lat, lon);
      } else {
        try {
          const resp = await fetch(`/api/identify?lat=${lat.toFixed(5)}&lon=${lon.toFixed(5)}`);
          if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
          data = await resp.json();
        } catch (apiErr) {
          if (!window.kopiIdentifyGrid) throw apiErr;
          data = window.kopiIdentifyGrid(lat, lon);
        }
      }
      const dyn = window.kopiDynInfo ? window.kopiDynInfo(lat, lon) : null;

      if (!data.valid) {
        identifyMarker.bindPopup(`
          <div class="p-3 text-xs font-sans text-slate-600">
            <b class="text-amber-800 block mb-1">Titik yang dipilih</b>
            <p>${data.msg}</p>
            <span class="text-[10px] text-slate-400 block mt-1">Koordinat: ${lat.toFixed(4)}°, ${lon.toFixed(4)}°</span>
          </div>
        `, { offset: [0, -6] }).openPopup();
        return;
      }

      // Update sidebar card
      const pCard = document.getElementById("pointIdentifyCard");
      pCard.classList.remove("hidden");

      document.getElementById("cardPointLocation").innerText = data.kabupaten;
      document.getElementById("cardPointCoords").innerText = `${data.lat.toFixed(4)}°, ${data.lon.toFixed(4)}°`;
      document.getElementById("cardPointElev").innerText = `${data.elevasi_mdpl} mdpl`;
      document.getElementById("cardPointRain").innerText = `${Number(data.curah_hujan_mm).toLocaleString("id-ID")} mm/tahun`;
      document.getElementById("cardPointSoil").innerText = data.tekstur_tanah;
      document.getElementById("cardPointScore").innerText = `${data.skor_mce} dari 4`;
      document.getElementById("cardPointDesc").innerText = data.rekomendasi;

      const badge = document.getElementById("cardPointClassBadge");
      badge.style.backgroundColor = data.warna_hex;
      badge.innerText = data.kelas_kesesuaian.split(" - ")[0];

      // Format rich map popup
      const popupHtml = `
        <div class="p-3.5 text-xs font-sans max-w-xs">
          <div class="border-b pb-1.5 mb-2 flex items-center justify-between">
            <div>
              <span class="text-[9px] font-bold text-sky-800 uppercase tracking-wider block">Data lahan di titik ini</span>
              <h3 class="font-bold text-slate-900 text-sm leading-tight">${data.kabupaten}</h3>
            </div>
            <span class="px-2 py-0.5 rounded text-[10px] font-bold text-white shadow-sm shrink-0" style="background-color: ${data.warna_hex}">
              ${data.kelas_kesesuaian.split(" - ")[0]}
            </span>
          </div>

          <div class="grid grid-cols-2 gap-1.5 bg-slate-50 p-2 rounded border border-slate-200 mb-2 text-[11px]">
            <div>
              <span class="text-slate-500 block text-[9px] uppercase font-semibold">Ketinggian</span>
              <b class="text-slate-900 text-xs">${data.elevasi_mdpl} mdpl</b>
            </div>
            <div>
              <span class="text-slate-500 block text-[9px] uppercase font-semibold">Curah hujan</span>
              <b class="text-slate-900 text-xs">${Number(data.curah_hujan_mm).toLocaleString("id-ID")} mm/tahun</b>
            </div>
            <div class="col-span-2 pt-0.5 border-t border-slate-200/60">
              <span class="text-slate-500 text-[9px] uppercase font-semibold block">Tekstur tanah</span>
              <b class="text-slate-800 text-[10.5px]">${data.tekstur_tanah}</b>
            </div>
            <div class="col-span-2">
              <span class="text-slate-500 text-[9px] uppercase font-semibold block">Skor kesesuaian</span>
              <b class="text-emerald-700 text-xs">${data.skor_mce} dari 4</b>
            </div>
          </div>

          <div class="p-2 rounded border mb-2" style="background-color: ${data.warna_hex}15; border-color: ${data.warna_hex}40">
            <b class="text-[11px] block mb-0.5" style="color: ${data.warna_hex}">${data.kelas_kesesuaian}</b>
            <p class="text-[9.5px] text-slate-700 leading-tight">${data.rekomendasi}</p>
          </div>

          ${dyn ? `
          <div class="p-1.5 rounded border border-fuchsia-200 bg-fuchsia-50 mb-2 text-[10px] flex justify-between items-center">
            <span>Periode <b>${dyn.year}</b>${dyn.type === "input" ? " (data tambahan)" : ""}: hujan <b>${Number(dyn.rain).toLocaleString("id-ID")} mm</b></span>
            <span class="px-1.5 py-0.5 rounded text-white font-bold" style="background:${dyn.kelas.hex}">${dyn.kelas.kode}</span>
          </div>` : ""}
          <div class="text-[9px] text-slate-500 flex justify-between items-center pt-1 border-t">
            <span>Lintang: ${data.lat.toFixed(4)}° &bull; Bujur: ${data.lon.toFixed(4)}°</span>
            <span class="font-semibold text-emerald-800">Resolusi ${data.resolusi || "100 m"}</span>
          </div>
        </div>
      `;

      identifyMarker.bindPopup(popupHtml, { offset: [0, -6] }).openPopup();
    } catch (err) {
      console.error("Error identify point:", err);
    }
  };

  // Expose to window for external/automation calls
  window.identifyPoint = identifyPoint;

  // The grid module uses the same on-map legend as vector layers.
  const setLayerLegend = (id, title, entries) => {
    const group = document.getElementById(id);
    group.replaceChildren();
    group.hidden = !entries.length;
    if (title && entries.length) {
      const heading = document.createElement("b");
      heading.textContent = title;
      group.append(heading);
    }
    for (const { label, hex, shape = "area" } of entries) {
      const item = document.createElement("span");
      const symbol = document.createElement("i");
      symbol.className = `legend-symbol legend-${shape}`;
      symbol.style.color = hex;
      item.append(symbol, label);
      group.append(item);
    }
    const legend = document.getElementById("mapLegend");
    legend.hidden = !legend.querySelector("div:not([hidden])");
  };
  window.kopiSetLayerLegend = setLayerLegend;

  const bindVectorLayer = (toggleId, layer, legendId, title, entries, order) => {
    const toggle = document.getElementById(toggleId);
    const sync = () => {
      if (toggle.checked) {
        layer.addTo(map);
        if (order === "back") layer.bringToBack();
        if (order === "front") layer.bringToFront();
      } else {
        map.removeLayer(layer);
      }
      setLayerLegend(legendId, title, toggle.checked ? entries : []);
    };
    toggle.addEventListener("change", sync);
    sync();
  };

  // Load Suitability Polygons
  const loadSuitability = async () => {
    try {
      const resp = await fetch("data/kesesuaian_kopi_poligon.geojson");
      suitabilityGeoData = await resp.json();

      suitabilityLayer = L.geoJSON(suitabilityGeoData, {
        style: (feature) => ({
          fillColor: feature.properties.warna_hex || getColor(feature.properties.kelas_kode),
          weight: 0.5,
          opacity: 0.3,
          color: "#334155",
          fillOpacity: currentOpacity
        }),
        onEachFeature: (feature, layer) => {
          layer.on("click", (e) => {
            L.DomEvent.stopPropagation(e);
            identifyPoint(e.latlng.lat, e.latlng.lng);
          });
        }
      });

      const codes = [...new Set(suitabilityGeoData.features.map(f => f.properties.kelas_kode))];
      const entries = codes.sort((a, b) => b - a).map(code => ({
        hex: getColor(code), label: code === -9999 ? "Belum dapat dinilai" : getLabel(code)
      }));
      bindVectorLayer("chkSuitability", suitabilityLayer, "legendSuitability", "Kesesuaian (100 m)", entries, "back");

      // Opacity slider handler
      document.getElementById("sliderOpacity").addEventListener("input", (e) => {
        currentOpacity = e.target.value / 100;
        document.getElementById("opacityVal").innerText = `${e.target.value}%`;
        if (suitabilityLayer) {
          suitabilityLayer.setStyle({ fillOpacity: currentOpacity });
        }
      });

    } catch (err) {
      console.error("Gagal memuat poligon kesesuaian:", err);
    }
  };

  // Load Administrative Boundaries
  const loadAdmin = async () => {
    try {
      const resp = await fetch("data/lampung_kabupaten_rekap.geojson");
      kabGeoData = await resp.json();

      adminLayer = L.geoJSON(kabGeoData, {
        style: {
          color: "#0f172a",
          weight: 1.8,
          dashArray: "4, 3",
          fillColor: "#ffffff",
          fillOpacity: 0.0
        },
        onEachFeature: (feature, layer) => {
          const p = feature.properties;
          const name = p.KAB_KOTA || p.WADMKK;

          // Tooltip permanently visible for name
          layer.bindTooltip(name, {
            permanent: true,
            direction: "center",
            className: "bg-white/80 backdrop-blur-sm border border-slate-300 font-bold text-[10px] text-slate-800 rounded px-1.5 py-0.5 shadow-sm"
          });

          // Hover highlight & Point Identify on click
          layer.on({
            mouseover: (e) => {
              const l = e.target;
              l.setStyle({ weight: 2.5, color: "#15803d", fillOpacity: 0.08, fillColor: "#15803d" });
              l.bringToFront();
            },
            mouseout: (e) => {
              adminLayer.resetStyle(e.target);
            },
            click: (e) => {
              L.DomEvent.stopPropagation(e);
              identifyPoint(e.latlng.lat, e.latlng.lng);
            }
          });
        }
      });

      bindVectorLayer("chkAdmin", adminLayer, "legendAdmin", "", [
        { label: "Batas kabupaten/kota", shape: "line", hex: "#0f172a" }
      ]);
    } catch (err) {
      console.error("Gagal memuat batas administrasi:", err);
    }
  };

  // Load BMKG Weather & Rainfall Stations
  const loadStations = async () => {
    try {
      const resp = await fetch("data/stasiun_pos_hujan_lampung.geojson");
      const data = await resp.json();

      stationsLayer = L.geoJSON(data, {
        pointToLayer: (feature, latlng) => {
          const icon = L.divIcon({
            className: "custom-station-icon",
            html: `
              <div class="w-3 h-3 bg-sky-600 rounded-full border-2 border-white shadow-md hover:scale-125 transition-transform"></div>
            `,
            iconSize: [12, 12],
            iconAnchor: [6, 6]
          });
          return L.marker(latlng, { icon: icon });
        },
        onEachFeature: (feature, layer) => {
          const p = feature.properties;
          layer.bindTooltip(`<b>${p.NAMA_STASIUN}</b><br>${p.CH_TAHUNAN_MM} mm/tahun`, {
            direction: "right",
            offset: [6, 0],
            className: "bg-sky-950/90 text-white text-[10px] rounded px-1.5 py-0.5 border border-sky-500/30"
          });

          const popupHtml = `
            <div class="p-3 text-xs font-sans max-w-xs">
              <div class="flex items-center gap-1.5 mb-1.5 text-sky-700 font-bold border-b pb-1">
                <span class="w-2.5 h-2.5 rounded-full bg-sky-600 inline-block"></span>
                <span class="text-sm text-slate-900">${p.NAMA_STASIUN}</span>
              </div>
              <div class="bg-sky-50 text-sky-900 px-2 py-1 rounded font-semibold text-xs mb-2 border border-sky-200">
                Rata-rata curah hujan: <b>${Number(p.CH_TAHUNAN_MM).toLocaleString("id-ID")} mm/tahun</b>
              </div>
              <div class="text-slate-600 space-y-1 text-[11px]">
                <div>Wilayah: <b class="text-slate-800">${p.KAB_KOTA}</b></div>
                <div>Jenis pos: <b>${p.TIPE_POS}</b></div>
                <div class="text-[10px] text-slate-400 pt-1 border-t">${p.SUMBER} (1991–2020)</div>
              </div>
            </div>
          `;
          layer.bindPopup(popupHtml);
        }
      });

      bindVectorLayer("chkStations", stationsLayer, "legendStations", "", [
        { label: "Pos hujan BMKG", shape: "point", hex: "#0284c7" }
      ], "front");
    } catch (err) {
      console.error("Gagal memuat stasiun BMKG:", err);
    }
  };

  // Load Isohyet Lines
  const loadIsohyet = async () => {
    try {
      const resp = await fetch("data/isohyet_garis_lampung.geojson");
      const data = await resp.json();

      isohyetLayer = L.geoJSON(data, {
        style: {
          color: "#0284c7",
          weight: 1.5,
          dashArray: "4, 4",
          opacity: 0.85
        },
        onEachFeature: (feature, layer) => {
          const ch = feature.properties.CH_MM;
          layer.bindTooltip(`Isohyet: ${ch} mm/tahun`, {
            sticky: true,
            className: "bg-sky-900 text-white text-[10px] px-1 py-0.5 rounded shadow"
          });
        }
      });

      bindVectorLayer("chkIsohyet", isohyetLayer, "legendIsohyet", "", [
        { label: "Garis curah hujan", shape: "line", hex: "#0284c7" }
      ]);
    } catch (err) {
      console.error("Gagal memuat garis isohyet:", err);
    }
  };

  // Load Rain Zones
  const loadRainZones = async () => {
    try {
      const resp = await fetch("data/zona_curah_hujan_lampung.geojson");
      const data = await resp.json();

      const rainColors = {
        1: "#fef08a",
        2: "#bae6fd",
        3: "#38bdf8",
        4: "#0284c7",
        5: "#1e40af"
      };

      rainZonesLayer = L.geoJSON(data, {
        style: (feature) => ({
          fillColor: rainColors[feature.properties.ZONA_ID] || "#38bdf8",
          fillOpacity: 0.45,
          color: "#0369a1",
          weight: 0.6
        }),
        onEachFeature: (feature, layer) => {
          const p = feature.properties;
          layer.bindPopup(`
            <div class="p-2.5 text-xs font-sans max-w-xs">
              <b class="text-sky-900 text-sm block mb-1">${p.KLAS_HUJAN}</b>
              <div class="text-slate-600 text-[11px] space-y-0.5">
                <div>Rentang: <b>${p.RENTANG_CH}</b></div>
                <div>Kesesuaian untuk robusta: <b>${p.KESESUAIAN}</b></div>
              </div>
            </div>
          `);
        }
      });

      const zoneIds = [...new Set(data.features.map(f => f.properties.ZONA_ID))];
      const ranges = ["< 1.750", "1.750–<2.000", "2.000–<2.500", "2.500–<3.000", "≥ 3.000"];
      const entries = zoneIds.sort((a, b) => a - b).map(id => ({ label: ranges[id - 1], hex: rainColors[id] }));
      bindVectorLayer("chkRainZones", rainZonesLayer, "legendZones", "Zona curah hujan (mm/tahun)", entries, "back");
    } catch (err) {
      console.error("Gagal memuat zona hujan:", err);
    }
  };

  // Populate District Card in Sidebar
  const formatArea = ha => ha == null ? "–" : `${ha.toLocaleString("id-ID")} ha`;
  const showDistrictCard = (p) => {
    const card = document.getElementById("districtDetailCard");
    card.classList.remove("hidden");

    document.getElementById("cardDistName").innerText = p.KAB_KOTA || p.kabupaten;
    document.getElementById("cardDistScore").innerText = `Skor: ${p.skor_relatif || p.mean_score || 0}`;
    document.getElementById("cardDistArea").innerText = `${Number(p.luas_ha || p.total_ha || 0).toLocaleString("id-ID")} ha`;
    document.getElementById("cardDistS1").innerText = formatArea(p.s1_ha);
    document.getElementById("cardDistS2").innerText = formatArea(p.s2_ha);
    document.getElementById("cardDistElev").innerText = `${p.rata_elevasi_mdpl || p.mean_elev_mdpl || 0} mdpl`;
    document.getElementById("cardDistRain").innerText = `${p.rata_hujan_mm || p.mean_rain_mm || 0} mm`;

    const s1 = p.s1_pct || 0;
    const s2 = p.s2_pct || 0;
    const s3 = p.s3_pct || 0;
    const n = p.n_pct || 0;

    document.getElementById("barS1").style.width = `${s1}%`;
    document.getElementById("barS2").style.width = `${s2}%`;
    document.getElementById("barS3").style.width = `${s3}%`;
    document.getElementById("barN").style.width = `${n}%`;

    document.getElementById("txtS1").innerText = `${s1}%`;
    document.getElementById("txtS2").innerText = `${s2}%`;
    document.getElementById("txtS3").innerText = `${s3}%`;
    document.getElementById("txtN").innerText = `${n}%`;
  };

  // Clear Highlight
  const clearHighlight = () => {
    if (highlightGroup) highlightGroup.clearLayers();
    if (adminLayer) {
      adminLayer.setStyle({
        color: "#0f172a",
        weight: 1.8,
        dashArray: "4, 3",
        fillColor: "#ffffff",
        fillOpacity: 0.0
      });
    }
  };

  // Zoom to & Highlight District Boundary
  const zoomToDistrict = (name) => {
    if (!adminLayer) return;
    if (highlightGroup) highlightGroup.clearLayers();

    let targetLayer = null;
    let targetFeature = null;

    adminLayer.eachLayer((layer) => {
      const p = layer.feature.properties;
      const kName = p.KAB_KOTA || p.WADMKK;
      if (kName === name) {
        targetLayer = layer;
        targetFeature = layer.feature;
      }
    });

    if (targetLayer && targetFeature) {
      // 1. Soften/dim other boundaries
      adminLayer.setStyle((feat) => {
        const kName = feat.properties.KAB_KOTA || feat.properties.WADMKK;
        if (kName === name) {
          return { color: "transparent", weight: 0, fillOpacity: 0 };
        } else {
          return { color: "#64748b", weight: 1.2, dashArray: "3, 3", fillOpacity: 0 };
        }
      });

      // 2. High-contrast dual boundary highlight:
      // Outer dark casing (visible against light yellow/lime)
      const casing = L.geoJSON(targetFeature, {
        style: {
          color: "#090d16",
          weight: 6.5,
          opacity: 0.95,
          fill: false,
          interactive: false
        }
      });
      // Inner vibrant cyan/blue core with subtle tint (visible against dark green/red)
      const core = L.geoJSON(targetFeature, {
        style: {
          color: "#0284c7",
          weight: 3.5,
          opacity: 1,
          fill: true,
          fillColor: "#0284c7",
          fillOpacity: 0.08,
          interactive: false
        }
      });

      highlightGroup.addLayer(casing);
      highlightGroup.addLayer(core);
      highlightGroup.bringToFront();

      // Zoom to district with generous padding
      map.fitBounds(targetLayer.getBounds(), { padding: [60, 60], maxZoom: 11 });
      targetLayer.openPopup();
    }
  };

  // Load Stats & Populate Tables/Charts
  const loadStats = async () => {
    try {
      const resp = await fetch("data/rekap_kesesuaian_kabupaten.json");
      statsData = await resp.json();

      // 1. Populate Dropdown
      const sel = document.getElementById("districtSelect");
      statsData.forEach(item => {
        const opt = document.createElement("option");
        opt.value = item.kabupaten;
        opt.innerText = item.kabupaten;
        sel.appendChild(opt);
      });

      sel.addEventListener("change", (e) => {
        const val = e.target.value;
        if (val === "ALL") {
          document.getElementById("districtDetailCard").classList.add("hidden");
          clearHighlight();
          map.setView([-4.9, 105.1], 9);
        } else {
          const found = statsData.find(d => d.kabupaten === val);
          if (found) {
            showDistrictCard(found);
            zoomToDistrict(val);
          }
        }
      });

      // 2. Populate Rankings Table
      const tbody = document.getElementById("tableRankingsBody");
      tbody.innerHTML = "";
      const ranked = [...statsData].sort((a, b) => b.s1_ha - a.s1_ha || b.s2_ha - a.s2_ha);
      ranked.forEach((d, idx) => {
        const tr = document.createElement("tr");
        tr.className = "hover:bg-emerald-50/60 cursor-pointer transition-colors";
        tr.innerHTML = `
          <td class="p-2 font-medium text-slate-800 flex items-center gap-1.5">
            <span class="w-4 h-4 rounded-full bg-slate-100 text-slate-600 text-[10px] flex items-center justify-center font-bold">${idx + 1}</span>
            <span>${d.kabupaten.replace('Kabupaten ', '').replace('Kota ', '')}</span>
          </td>
          <td class="p-2 text-right">${formatArea(d.s1_ha)}<br>${d.s1_pct.toLocaleString("id-ID")}%</td>
          <td class="p-2 text-right">${formatArea(d.s2_ha)}<br>${d.s2_pct.toLocaleString("id-ID")}%</td>
          <td class="p-2 text-center font-bold text-slate-700">${d.mean_score}</td>
        `;
        tr.addEventListener("click", () => {
          showDistrictCard(d);
          zoomToDistrict(d.kabupaten);
          document.getElementById("districtSelect").value = d.kabupaten;
        });
        tbody.appendChild(tr);
      });

      // 3. Render Chart.js
      renderCharts(ranked);

      // Reset button
      document.getElementById("btnResetView").addEventListener("click", () => {
        sel.value = "ALL";
        document.getElementById("districtDetailCard").classList.add("hidden");
        document.getElementById("pointIdentifyCard").classList.add("hidden");
        if (identifyMarker) {
          map.removeLayer(identifyMarker);
          identifyMarker = null;
        }
        clearHighlight();
        map.setView([-4.9, 105.1], 9);
      });

    } catch (err) {
      console.error("Gagal memuat rekap statistik:", err);
    }
  };

  // Render Charts
  const renderCharts = (data) => {
    if (!window.Chart) return;
    // Bar Chart
    const ctxBar = document.getElementById("chartPotensi").getContext("2d");
    const labels = data.map(d => d.kabupaten.replace('Kabupaten ', '').replace('Kota ', ''));
    const s1Data = data.map(d => d.s1_ha);
    const s2Data = data.map(d => d.s2_ha);

    new Chart(ctxBar, {
      type: "bar",
      data: {
        labels: labels,
        datasets: [
          {
            label: "S1 Sangat Sesuai",
            data: s1Data,
            backgroundColor: "#15803d",
            borderRadius: 4
          },
          {
            label: "S2 Cukup Sesuai",
            data: s2Data,
            backgroundColor: "#84cc16",
            borderRadius: 4
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          x: { stacked: false, ticks: { font: { size: 9 }, maxRotation: 45 } },
          y: { stacked: false, ticks: { font: { size: 9 } } }
        },
        plugins: {
          legend: { position: "top", labels: { boxWidth: 10, font: { size: 10 } } }
        }
      }
    });

    // Pie Chart
    const ctxPie = document.getElementById("chartPie").getContext("2d");
    new Chart(ctxPie, {
      type: "doughnut",
      data: {
        labels: ["S1 Sangat Sesuai", "S2 Cukup Sesuai", "S3 Sesuai Marjinal", "N Tidak Sesuai"],
        datasets: [{
          data: [36468, 1022085, 2137572, 17573],
          backgroundColor: ["#15803d", "#84cc16", "#eab308", "#ef4444"],
          borderWidth: 2
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { position: "right", labels: { boxWidth: 10, font: { size: 10 } } }
        }
      }
    });
  };

  // Run initialization
  if (!window.L) {
    document.querySelector(".workspace").classList.add("preview-only");
    document.querySelector(".map-preview").hidden = false;
    return;
  }
  initMap();
  new ResizeObserver(() => map.invalidateSize()).observe(document.getElementById("map"));
  Promise.all([
    loadSuitability(),
    loadAdmin(),
    loadStats(),
    loadStations(),
    loadIsohyet(),
    loadRainZones()
  ]).then(() => {
    setTimeout(() => {
      if (map) map.invalidateSize();
    }, 200);
  });
  window.addEventListener("resize", () => {
    if (map) map.invalidateSize();
  });
});
