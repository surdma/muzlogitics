// On the Go — Unified Mapbox GL JS v3 + Zero-Token Dark Tile Fallback Engine

(function () {
  function buildArcCoordinates(oLat, oLng, dLat, dLng, mode, steps = 48) {
    const coords = [];
    const dist = Math.hypot(dLat - oLat, dLng - oLng);
    const arcLift = mode === "AIR" ? Math.min(8, dist * 0.14) : mode === "SEA" ? Math.min(4, dist * 0.08) : 0;

    for (let i = 0; i <= steps; i++) {
      const t = i / steps;
      const lat = oLat + (dLat - oLat) * t + Math.sin(Math.PI * t) * arcLift;
      const lng = oLng + (dLng - oLng) * t;
      coords.push([lng, lat]);
    }
    return coords;
  }

  function makePinHtml(variant, label) {
    if (variant === "cargo") {
      return `
        <div class="relative flex items-center justify-center" title="${label}">
          <span class="otg-beacon absolute h-6 w-6 rounded-full bg-[#EA580C]/30 text-[#EA580C]"></span>
          <span class="relative h-4 w-4 rounded-full bg-[#EA580C] border-2 border-white shadow-lg"></span>
        </div>`;
    }
    if (variant === "origin") {
      return `<div class="h-3.5 w-3.5 rounded-full bg-white border-[3px] border-[#EA580C] shadow-md" title="${label}"></div>`;
    }
    if (variant === "destination") {
      return `<div class="h-3.5 w-3.5 rounded-full bg-emerald-500 border-2 border-white shadow-md" title="${label}"></div>`;
    }
    if (variant === "vehicle-maintenance") {
      return `<div class="h-4 w-4 rounded-full bg-red-600 border-2 border-white shadow-md" title="${label}"></div>`;
    }
    return `<div class="h-3 w-3 rounded-full bg-stone-300 border-2 border-stone-900 shadow-sm" title="${label}"></div>`;
  }

  class OtgMapEngine {
    constructor(containerId, options = {}) {
      this.containerId = containerId;
      this.token = (options.token || "").trim();
      this.defaultStyle = options.style || "mapbox://styles/mapbox/dark-v11";
      this.engine = this.token.startsWith("pk.") && typeof mapboxgl !== "undefined" ? "mapbox" : "leaflet";

      this.map = null;
      this.containerEl = null;
      this.markers = [];
      this.layers = [];
      this.currentRoute = [];
      this.currentShipment = null;
      this.simTimer = null;
      this.simProgress = 0;
      this.isSimulating = false;
      this.cargoMarker = null;
      this.baseTileLayer = null;

      this._initMap();
    }

    _initMap() {
      const el = document.getElementById(this.containerId);
      if (!el) return;
      this.containerEl = el;

      if (this.engine === "mapbox") {
        mapboxgl.accessToken = this.token;
        this.map = new mapboxgl.Map({
          container: this.containerId,
          style: this.defaultStyle,
          center: [3.3792, 6.5244],
          zoom: 4,
          attributionControl: false,
        });
        this.map.addControl(new mapboxgl.NavigationControl({ showCompass: false }), "top-right");
      } else if (typeof L !== "undefined") {
        this.map = L.map(this.containerId, {
          center: [6.5244, 3.3792],
          zoom: 4,
          zoomControl: true,
          attributionControl: false,
        });
        this.setStyle("dark");
      }
    }

    setStyle(preset) {
      if (!this.map) return;
      if (this.engine === "mapbox") {
        const styleMap = {
          dark: "mapbox://styles/mapbox/dark-v11",
          streets: "mapbox://styles/mapbox/streets-v12",
          satellite: "mapbox://styles/mapbox/satellite-streets-v12",
        };
        const target = styleMap[preset] || styleMap.dark;
        this.map.setStyle(target);
        this.map.once("style.load", () => {
          if (this.currentShipment) this.renderShipment(this.currentShipment);
        });
      } else if (typeof L !== "undefined") {
        const urls = {
          dark: "https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png",
          streets: "https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png",
          satellite: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        };
        if (this.baseTileLayer) this.map.removeLayer(this.baseTileLayer);
        this.baseTileLayer = L.tileLayer(urls[preset] || urls.dark, { maxZoom: 18 }).addTo(this.map);
      }
    }

    clearOverlays() {
      this.stopSimulation();
      if (this.engine === "mapbox") {
        this.markers.forEach((m) => m.remove());
        this.markers = [];
        if (this.map && this.map.isStyleLoaded()) {
          ["otg-route-remaining", "otg-route-completed"].forEach((id) => {
            if (this.map.getLayer(id)) this.map.removeLayer(id);
            if (this.map.getSource(id)) this.map.removeSource(id);
          });
        }
      } else if (this.map && typeof L !== "undefined") {
        this.markers.forEach((m) => this.map.removeLayer(m));
        this.layers.forEach((l) => this.map.removeLayer(l));
        this.markers = [];
        this.layers = [];
      }
      this.cargoMarker = null;
    }

    async _fetchRoadRoute(oLat, oLng, dLat, dLng) {
      if (!this.token.startsWith("pk.")) return null;
      try {
        const url = `https://api.mapbox.com/directions/v5/mapbox/driving/${oLng},${oLat};${dLng},${dLat}?geometries=geojson&overview=full&access_token=${encodeURIComponent(this.token)}`;
        const res = await fetch(url);
        if (!res.ok) return null;
        const data = await res.json();
        const coords = data?.routes?.[0]?.geometry?.coordinates;
        return Array.isArray(coords) && coords.length > 1 ? coords : null;
      } catch (e) {
        return null;
      }
    }

    async renderShipment(shipment) {
      if (!this.map || !shipment) return;
      this.currentShipment = shipment;

      const draw = async () => {
        this.clearOverlays();

        const oLat = Number(shipment.origin_lat ?? 6.5244);
        const oLng = Number(shipment.origin_lng ?? 3.3792);
        const dLat = Number(shipment.destination_lat ?? 9.0765);
        const dLng = Number(shipment.destination_lng ?? 7.3986);
        const progress = Math.max(0, Math.min(100, Number(shipment.progress ?? shipment.progress_pct ?? 50)));
        const mode = (shipment.shipment_mode || "LAND").toUpperCase();

        let routeCoords = null;
        if (mode === "LAND" && this.engine === "mapbox") {
          routeCoords = await this._fetchRoadRoute(oLat, oLng, dLat, dLng);
        }
        if (!routeCoords) {
          routeCoords = buildArcCoordinates(oLat, oLng, dLat, dLng, mode, 48);
        }

        this.currentRoute = routeCoords;
        const splitIdx = Math.max(1, Math.min(routeCoords.length - 1, Math.round((progress / 100) * (routeCoords.length - 1))));
        const completedCoords = routeCoords.slice(0, splitIdx + 1);
        const hasExactGps =
          shipment.current_lat != null &&
          shipment.current_lng != null &&
          (Number(shipment.current_lat) !== oLat || Number(shipment.current_lng) !== oLng || progress <= 10);
        const liveCoord = hasExactGps
          ? [Number(shipment.current_lng), Number(shipment.current_lat)]
          : routeCoords[splitIdx];
        this.simProgress = splitIdx;

        if (this.engine === "mapbox") {
          this.map.addSource("otg-route-remaining", {
            type: "geojson",
            data: { type: "Feature", geometry: { type: "LineString", coordinates: routeCoords } },
          });
          this.map.addLayer({
            id: "otg-route-remaining",
            type: "line",
            source: "otg-route-remaining",
            paint: { "line-color": "#A8A29E", "line-width": 2.5, "line-dasharray": [2, 2], "line-opacity": 0.55 },
          });

          this.map.addSource("otg-route-completed", {
            type: "geojson",
            data: { type: "Feature", geometry: { type: "LineString", coordinates: completedCoords } },
          });
          this.map.addLayer({
            id: "otg-route-completed",
            type: "line",
            source: "otg-route-completed",
            paint: { "line-color": "#EA580C", "line-width": 3.5, "line-opacity": 0.95 },
          });

          this._addMapboxMarker([oLng, oLat], "origin", `Origin: ${shipment.origin}`);
          this._addMapboxMarker([dLng, dLat], "destination", `Destination: ${shipment.destination}`);

          (shipment.history || []).forEach((h) => {
            if (h.lat != null && h.lng != null) {
              this._addMapboxMarker([Number(h.lng), Number(h.lat)], "checkpoint", `${h.location} (${h.status})`);
            }
          });

          this.cargoMarker = this._addMapboxMarker(
            liveCoord,
            "cargo",
            `${shipment.tracking_number} · ${shipment.status} (${progress}%)`
          );

          const bounds = new mapboxgl.LngLatBounds();
          routeCoords.forEach((c) => bounds.extend(c));
          this.map.fitBounds(bounds, { padding: 56, duration: 700, maxZoom: 11 });
        } else if (typeof L !== "undefined") {
          const latLngRoute = routeCoords.map(([lng, lat]) => [lat, lng]);
          const latLngDone = completedCoords.map(([lng, lat]) => [lat, lng]);

          const remLine = L.polyline(latLngRoute, {
            color: "#A8A29E",
            weight: 2.5,
            opacity: 0.55,
            dashArray: "6 6",
          }).addTo(this.map);
          const doneLine = L.polyline(latLngDone, {
            color: "#EA580C",
            weight: 3.5,
            opacity: 0.95,
          }).addTo(this.map);
          this.layers.push(remLine, doneLine);

          this._addLeafletMarker([oLat, oLng], "origin", `<strong>Origin</strong><br/>${shipment.origin}`);
          this._addLeafletMarker([dLat, dLng], "destination", `<strong>Destination</strong><br/>${shipment.destination}`);

          (shipment.history || []).forEach((h) => {
            if (h.lat != null && h.lng != null) {
              this._addLeafletMarker([Number(h.lat), Number(h.lng)], "checkpoint", `<strong>${h.location}</strong><br/>${h.status} · ${h.timestamp}`);
            }
          });

          this.cargoMarker = this._addLeafletMarker(
            [liveCoord[1], liveCoord[0]],
            "cargo",
            `<strong>${shipment.tracking_number}</strong><br/>${shipment.shipment_mode} · ${shipment.status} (${progress}%)`
          );

          this.map.fitBounds(L.latLngBounds(latLngRoute), { padding: [48, 48], maxZoom: 11 });
        }
      };

      if (this.engine === "mapbox" && !this.map.isStyleLoaded()) {
        this.map.once("load", draw);
      } else {
        draw();
      }
    }

    renderFleet(vehicles, onSelect) {
      if (!this.map || !Array.isArray(vehicles)) return;

      const draw = () => {
        this.clearOverlays();
        const coords = [];

        vehicles.forEach((v) => {
          const lat = Number(v.current_lat ?? v.lat ?? 6.5244);
          const lng = Number(v.current_lng ?? v.lng ?? 3.3792);
          coords.push([lng, lat]);
          const variant = v.status === "MAINTENANCE" ? "vehicle-maintenance" : "cargo";
          const popupHtml = `
            <div style="font-family:Inter,sans-serif;font-size:12px;line-height:1.4;color:#1C1917;">
              <strong style="font-family:JetBrains Mono,monospace;">${v.unit_code || v.unit}</strong>
              <span style="margin-left:6px;padding:1px 6px;border-radius:999px;background:#FFF7ED;color:#C2410C;font-weight:600;font-size:10px;">${v.status}</span>
              <div style="margin-top:4px;color:#57534E;">${v.vehicle_type || v.vehicle}</div>
              <div style="margin-top:2px;font-weight:600;">${v.assigned_corridor || v.corridor}</div>
              <div style="margin-top:4px;font-family:JetBrains Mono,monospace;font-size:11px;color:#78716C;">Load ${v.utilization_pct ?? v.load}% · Fuel ${v.fuel_level_pct ?? v.fuel ?? 85}%</div>
            </div>`;

          if (this.engine === "mapbox") {
            const m = this._addMapboxMarker([lng, lat], variant, popupHtml, true);
            if (onSelect) m.getElement().addEventListener("click", () => onSelect(v));
          } else if (typeof L !== "undefined") {
            const m = this._addLeafletMarker([lat, lng], variant, popupHtml);
            if (onSelect) m.on("click", () => onSelect(v));
          }
        });

        if (coords.length > 0) {
          if (this.engine === "mapbox") {
            const bounds = new mapboxgl.LngLatBounds();
            coords.forEach((c) => bounds.extend(c));
            this.map.fitBounds(bounds, { padding: 60, maxZoom: 7, duration: 700 });
          } else if (typeof L !== "undefined") {
            this.map.fitBounds(
              L.latLngBounds(coords.map(([lng, lat]) => [lat, lng])),
              { padding: [50, 50], maxZoom: 7 }
            );
          }
        }
      };

      if (this.engine === "mapbox" && !this.map.isStyleLoaded()) {
        this.map.once("load", draw);
      } else {
        draw();
      }
    }

    _addMapboxMarker(lngLat, variant, popupText, isHtml = false) {
      const el = document.createElement("div");
      el.innerHTML = makePinHtml(variant, isHtml ? "" : popupText);
      const popup = new mapboxgl.Popup({ offset: 14, closeButton: false });
      if (isHtml) popup.setHTML(popupText);
      else popup.setText(popupText);
      const marker = new mapboxgl.Marker({ element: el.firstElementChild })
        .setLngLat(lngLat)
        .setPopup(popup)
        .addTo(this.map);
      this.markers.push(marker);
      return marker;
    }

    _addLeafletMarker(latLng, variant, popupHtml) {
      const icon = L.divIcon({
        className: "otg-leaflet-pin",
        html: makePinHtml(variant, ""),
        iconSize: [20, 20],
        iconAnchor: [10, 10],
      });
      const marker = L.marker(latLng, { icon }).bindPopup(popupHtml).addTo(this.map);
      this.markers.push(marker);
      return marker;
    }

    flyTo(lat, lng, zoom = 9) {
      if (!this.map || lat == null || lng == null) return;
      if (this.engine === "mapbox") {
        this.map.flyTo({ center: [Number(lng), Number(lat)], zoom, duration: 900 });
      } else if (typeof L !== "undefined") {
        this.map.flyTo([Number(lat), Number(lng)], zoom, { duration: 0.9 });
      }
    }

    recenter() {
      if (this.currentShipment) this.renderShipment(this.currentShipment);
    }

    resize() {
      if (!this.map) return;
      if (this.engine === "mapbox") this.map.resize();
      else if (typeof L !== "undefined") this.map.invalidateSize();
    }

    toggleSimulation(onStep) {
      if (this.isSimulating) {
        this.stopSimulation();
        return false;
      }
      if (!this.currentRoute.length || !this.cargoMarker) return false;
      if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return false;

      this.isSimulating = true;
      this.simTimer = setInterval(() => {
        this.simProgress = (this.simProgress + 1) % this.currentRoute.length;
        const pt = this.currentRoute[this.simProgress];
        if (this.engine === "mapbox") {
          this.cargoMarker.setLngLat(pt);
          const src = this.map.getSource("otg-route-completed");
          if (src) {
            src.setData({
              type: "Feature",
              geometry: { type: "LineString", coordinates: this.currentRoute.slice(0, this.simProgress + 1) },
            });
          }
        } else if (typeof L !== "undefined") {
          this.cargoMarker.setLatLng([pt[1], pt[0]]);
        }
        if (onStep) onStep(Math.round((this.simProgress / (this.currentRoute.length - 1)) * 100));
      }, 220);
      return true;
    }

    stopSimulation() {
      if (this.simTimer) {
        clearInterval(this.simTimer);
        this.simTimer = null;
      }
      this.isSimulating = false;
    }

    destroy() {
      this.stopSimulation();
      if (this.map) {
        try {
          this.map.remove();
        } catch (e) {}
      }
      this.map = null;
      this.containerEl = null;
    }
  }

  window.OtgMapEngine = OtgMapEngine;
})();
