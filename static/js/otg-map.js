// On the Go — Unified Mapbox GL JS v3 + Advanced Controls + Dark Fallback Engine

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
      return `<div class="h-4 w-4 rounded-full bg-red-600 border-2 border-white shadow-lg" title="${label}"></div>`;
    }
    if (variant === "vehicle-active") {
      return `<div class="h-4 w-4 rounded-full bg-emerald-600 border-2 border-white shadow-lg" title="${label}"></div>`;
    }
    if (variant === "vehicle-idle") {
      return `<div class="h-3.5 w-3.5 rounded-full bg-stone-500 border-2 border-white shadow-md" title="${label}"></div>`;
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
      this.viewMode = "3d";
      this.theme = "dark";
      this.trafficVisible = false;
      this.markers = [];
      this.layers = [];
      this.currentRoute = [];
      this.currentShipment = null;
      this.currentFleet = null;
      this.currentFleetCallback = null;
      this.currentLiveCoord = null;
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
          zoom: 15,
          pitch: 60,
          bearing: -18,
          antialias: true,
          attributionControl: false,
        });

        // Full Suite of Native Mapbox Advanced Controls
        this.map.addControl(
          new mapboxgl.NavigationControl({ showCompass: true, showZoom: true, visualizePitch: true }),
          "top-right"
        );
        this.map.addControl(new mapboxgl.FullscreenControl(), "top-right");
        this.map.addControl(
          new mapboxgl.GeolocateControl({
            positionOptions: { enableHighAccuracy: true },
            trackUserLocation: true,
            showUserHeading: true,
          }),
          "top-right"
        );
        this.map.addControl(new mapboxgl.ScaleControl({ maxWidth: 110, unit: "metric" }), "bottom-left");

        this.map.on("style.load", () => {
          this._ensure3dBuildings();
          if (this.trafficVisible) this._ensureTrafficLayer(true);
        });
      } else if (typeof L !== "undefined") {
        this.map = L.map(this.containerId, {
          center: [6.5244, 3.3792],
          zoom: 15,
          zoomControl: true,
          attributionControl: false,
        });
        L.control.scale({ imperial: false, position: "bottomleft" }).addTo(this.map);
        this.setStyle("dark");
      }
    }

    _ensure3dBuildings() {
      if (this.engine !== "mapbox" || !this.map || !this.map.getSource("composite")) return;
      if (this.map.getLayer("otg-3d-buildings")) {
        this.map.setLayoutProperty("otg-3d-buildings", "visibility", this.viewMode === "3d" ? "visible" : "none");
        return;
      }
      try {
        const layers = this.map.getStyle().layers || [];
        const labelLayerId = layers.find(
          (layer) => layer.type === "symbol" && layer.layout && layer.layout["text-field"]
        )?.id;

        this.map.addLayer(
          {
            id: "otg-3d-buildings",
            source: "composite",
            "source-layer": "building",
            filter: ["==", "extrude", "true"],
            type: "fill-extrusion",
            minzoom: 13,
            layout: { visibility: this.viewMode === "3d" ? "visible" : "none" },
            paint: {
              "fill-extrusion-color": this.theme === "light" || this.theme === "streets" ? "#D6D3D1" : "#292524",
              "fill-extrusion-height": ["interpolate", ["linear"], ["zoom"], 13, 0, 14.5, ["get", "height"]],
              "fill-extrusion-base": ["interpolate", ["linear"], ["zoom"], 13, 0, 14.5, ["get", "min_height"]],
              "fill-extrusion-opacity": 0.78,
            },
          },
          labelLayerId
        );
      } catch (e) {}
    }

    _ensureTrafficLayer(visible) {
      if (this.engine !== "mapbox" || !this.map || !this.map.isStyleLoaded()) return;
      try {
        if (!this.map.getSource("otg-traffic")) {
          this.map.addSource("otg-traffic", {
            type: "vector",
            url: "mapbox://mapbox.mapbox-traffic-v1",
          });
        }
        if (!this.map.getLayer("otg-traffic-layer")) {
          this.map.addLayer({
            id: "otg-traffic-layer",
            type: "line",
            source: "otg-traffic",
            "source-layer": "traffic",
            layout: { visibility: visible ? "visible" : "none" },
            paint: {
              "line-width": 2.5,
              "line-color": [
                "match",
                ["get", "congestion"],
                "low", "#22C55E",
                "moderate", "#EAB308",
                "heavy", "#EA580C",
                "severe", "#DC2626",
                "#78716C",
              ],
            },
          });
        } else {
          this.map.setLayoutProperty("otg-traffic-layer", "visibility", visible ? "visible" : "none");
        }
      } catch (e) {}
    }

    setStyle(preset) {
      if (!this.map) return;
      this.theme = preset || "dark";

      if (this.engine === "mapbox") {
        const styleMap = {
          dark: "mapbox://styles/mapbox/dark-v11",
          streets: "mapbox://styles/mapbox/streets-v12",
          satellite: "mapbox://styles/mapbox/satellite-streets-v12",
          light: "mapbox://styles/mapbox/light-v11",
        };
        this.map.setStyle(styleMap[this.theme] || styleMap.dark);
        this.map.once("style.load", () => {
          this._ensure3dBuildings();
          if (this.trafficVisible) this._ensureTrafficLayer(true);
          if (this.currentShipment) this.renderShipment(this.currentShipment);
          else if (this.currentFleet) this.renderFleet(this.currentFleet, this.currentFleetCallback);
        });
      } else if (typeof L !== "undefined") {
        const urls = {
          dark: "https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png",
          streets: "https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png",
          satellite: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
          light: "https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png",
        };
        if (this.baseTileLayer) this.map.removeLayer(this.baseTileLayer);
        this.baseTileLayer = L.tileLayer(urls[this.theme] || urls.dark, { maxZoom: 19 }).addTo(this.map);
      }
    }

    setViewMode(mode) {
      this.viewMode = mode === "2d" ? "2d" : "3d";
      if (!this.map) return;

      const is3d = this.viewMode === "3d";
      if (this.engine === "mapbox") {
        if (this.map.getLayer("otg-3d-buildings")) {
          this.map.setLayoutProperty("otg-3d-buildings", "visibility", is3d ? "visible" : "none");
        }
        const center = this.currentLiveCoord || this.map.getCenter();
        this.map.easeTo({
          center,
          zoom: Math.max(this.map.getZoom(), 15.5),
          pitch: is3d ? 62 : 0,
          bearing: is3d ? -18 : 0,
          duration: 700,
          essential: true,
        });
      } else if (this.containerEl) {
        this.containerEl.style.transition = "transform 450ms cubic-bezier(0.22, 1, 0.36, 1)";
        this.containerEl.style.transform = is3d ? "perspective(1100px) rotateX(22deg) scale(1.08)" : "none";
        if (this.currentLiveCoord) {
          this.flyTo(this.currentLiveCoord[1], this.currentLiveCoord[0], 15.5);
        }
      }
    }

    toggleTraffic() {
      this.trafficVisible = !this.trafficVisible;
      this._ensureTrafficLayer(this.trafficVisible);
      return this.trafficVisible;
    }

    rotateBy(deg) {
      if (this.engine !== "mapbox" || !this.map) return;
      this.map.easeTo({ bearing: this.map.getBearing() + deg, duration: 400, essential: true });
    }

    resetNorth() {
      if (this.engine !== "mapbox" || !this.map) return;
      this.map.easeTo({ bearing: 0, pitch: this.viewMode === "3d" ? 60 : 0, duration: 500, essential: true });
    }

    clearOverlays() {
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
      this.currentFleet = null;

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
        this.currentLiveCoord = liveCoord;

        if (this.engine === "mapbox") {
          this.map.addSource("otg-route-remaining", {
            type: "geojson",
            data: { type: "Feature", geometry: { type: "LineString", coordinates: routeCoords } },
          });
          this.map.addLayer({
            id: "otg-route-remaining",
            type: "line",
            source: "otg-route-remaining",
            paint: { "line-color": "#A8A29E", "line-width": 2.5, "line-dasharray": [2, 2], "line-opacity": 0.6 },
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

          this._addMapboxMarker(
            liveCoord,
            "cargo",
            `${shipment.tracking_number} · ${shipment.status} (${progress}%)`
          );

          this.resize();
          const is3d = this.viewMode === "3d";
          this.map.flyTo({
            center: liveCoord,
            zoom: 15.5,
            pitch: is3d ? 62 : 0,
            bearing: is3d ? -18 : 0,
            speed: 1.6,
            curve: 1.2,
            essential: true,
          });
        } else if (typeof L !== "undefined") {
          const latLngRoute = routeCoords.map(([lng, lat]) => [lat, lng]);
          const latLngDone = completedCoords.map(([lng, lat]) => [lat, lng]);

          const remLine = L.polyline(latLngRoute, { color: "#A8A29E", weight: 2.5, opacity: 0.6, dashArray: "6 6" }).addTo(this.map);
          const doneLine = L.polyline(latLngDone, { color: "#EA580C", weight: 3.5, opacity: 0.95 }).addTo(this.map);
          this.layers.push(remLine, doneLine);

          this._addLeafletMarker([oLat, oLng], "origin", `<strong>Origin</strong><br/>${shipment.origin}`);
          this._addLeafletMarker([dLat, dLng], "destination", `<strong>Destination</strong><br/>${shipment.destination}`);

          (shipment.history || []).forEach((h) => {
            if (h.lat != null && h.lng != null) {
              this._addLeafletMarker([Number(h.lat), Number(h.lng)], "checkpoint", `<strong>${h.location}</strong><br/>${h.status}`);
            }
          });

          this._addLeafletMarker(
            [liveCoord[1], liveCoord[0]],
            "cargo",
            `<strong>${shipment.tracking_number}</strong><br/>${shipment.shipment_mode} · ${shipment.status} (${progress}%)`
          );

          this.resize();
          this.map.flyTo([liveCoord[1], liveCoord[0]], 15.5, { duration: 0.9 });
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
      this.currentFleet = vehicles;
      this.currentFleetCallback = onSelect;
      this.currentShipment = null;

      const draw = () => {
        this.clearOverlays();
        const coords = [];

        vehicles.forEach((v) => {
          const lat = Number(v.current_lat ?? v.lat ?? 6.5244);
          const lng = Number(v.current_lng ?? v.lng ?? 3.3792);
          coords.push([lng, lat]);
          const variant =
            v.status === "MAINTENANCE"
              ? "vehicle-maintenance"
              : v.status === "ACTIVE"
              ? "vehicle-active"
              : v.status === "IDLE"
              ? "vehicle-idle"
              : "cargo";
          const dossierLink = v.active_shipment_url
            ? `<div style="margin-top:6px;"><a href="${v.active_shipment_url}" style="color:#EA580C;font-weight:700;text-decoration:none;">View Shipment Dossier &rarr;</a></div>`
            : "";
          const popupHtml = `
            <div style="font-family:Inter,sans-serif;font-size:12px;line-height:1.45;color:#1C1917;min-width:190px;">
              <strong style="font-family:JetBrains Mono,monospace;">${v.unit_code || v.unit}</strong>
              <span style="margin-left:6px;padding:1px 6px;border-radius:999px;background:#FFF7ED;color:#C2410C;font-weight:600;font-size:10px;">${v.status}</span>
              <div style="margin-top:4px;font-weight:600;">${v.driver_name || "Unassigned Driver"}</div>
              <div style="color:#57534E;">${v.vehicle_type || v.vehicle}</div>
              <div style="margin-top:3px;font-family:JetBrains Mono,monospace;font-size:11px;color:#78716C;">${v.speed_kmh ?? 0} km/h · Load ${v.utilization_pct ?? v.load}% · Fuel ${v.fuel_level_pct ?? 85}%</div>
              ${dossierLink}
            </div>`;

          if (this.engine === "mapbox") {
            const m = this._addMapboxMarker([lng, lat], variant, popupHtml, true);
            m.getElement().addEventListener("click", () => {
              this.flyTo(lat, lng, 15.5);
              if (onSelect) onSelect(v);
            });
          } else if (typeof L !== "undefined") {
            const m = this._addLeafletMarker([lat, lng], variant, popupHtml);
            m.on("click", () => {
              this.flyTo(lat, lng, 15.5);
              if (onSelect) onSelect(v);
            });
          }
        });

        if (coords.length > 0) {
          this.currentLiveCoord = coords[0];
          if (this.engine === "mapbox") {
            const bounds = new mapboxgl.LngLatBounds();
            coords.forEach((c) => bounds.extend(c));
            this.map.fitBounds(bounds, { padding: 60, maxZoom: 11, duration: 700 });
          } else if (typeof L !== "undefined") {
            this.map.fitBounds(
              L.latLngBounds(coords.map(([lng, lat]) => [lat, lng])),
              { padding: [50, 50], maxZoom: 11 }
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

    flyTo(lat, lng, zoom = 15.5) {
      const nLat = Number(lat);
      const nLng = Number(lng);
      if (!this.map || !Number.isFinite(nLat) || !Number.isFinite(nLng)) return;
      this.currentLiveCoord = [nLng, nLat];
      this.resize();
      const is3d = this.viewMode === "3d";
      if (this.engine === "mapbox") {
        this.map.flyTo({
          center: [nLng, nLat],
          zoom,
          pitch: is3d ? 62 : 0,
          bearing: is3d ? -18 : 0,
          speed: 1.6,
          curve: 1.2,
          essential: true,
        });
      } else if (typeof L !== "undefined") {
        this.map.flyTo([nLat, nLng], zoom, { duration: 0.9 });
      }
    }

    focusCurrent(zoom = 15.5) {
      if (!this.currentLiveCoord) return;
      this.flyTo(this.currentLiveCoord[1], this.currentLiveCoord[0], zoom);
    }

    fitRoute() {
      if (!this.map || !this.currentRoute.length) return;
      this.resize();
      if (this.engine === "mapbox") {
        const bounds = new mapboxgl.LngLatBounds();
        this.currentRoute.forEach((c) => bounds.extend(c));
        this.map.fitBounds(bounds, { padding: 56, duration: 800, maxZoom: 12 });
      } else if (typeof L !== "undefined") {
        this.map.fitBounds(
          L.latLngBounds(this.currentRoute.map(([lng, lat]) => [lat, lng])),
          { padding: [48, 48], maxZoom: 12 }
        );
      }
    }

    recenter() {
      this.fitRoute();
    }

    resize() {
      if (!this.map) return;
      if (this.engine === "mapbox") this.map.resize();
      else if (typeof L !== "undefined") this.map.invalidateSize();
    }

    destroy() {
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
