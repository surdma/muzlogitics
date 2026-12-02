# Mapbox Geospatial Integration Design — On the Go

**Date:** 2026-12-02  
**Status:** Approved (Approach A — Hybrid Coordinate-Backed Mapbox GL JS + Directions API + Zero-Token Dark Fallback)

## 1. Architecture Overview
- **Single Geospatial Engine (`static/js/otg-map.js`)**: Powers both the consumer **Track Shipment** map (`/shipment`) and the enterprise **Admin Fleet Command Map** (`/dashboard/#fleet`).
- **Dual-Engine Resilience**:
  - When `MAPBOX_ACCESS_TOKEN` is configured (via `.env` or `SiteConfiguration.mapbox_access_token` in Admin CMS), initializes **Mapbox GL JS v3** (`dark-v11`, `streets-v12`, `satellite-streets-v12`) with **Mapbox Directions API** road routing for `LAND` shipments and geodesic curves for `AIR` / `SEA`.
  - When no token is set yet, renders the same interactive dark-obsidian telemetry experience using **Leaflet + CARTO Dark Matter** real-world tiles so the map is immediately zoomable and functional out of the box.

## 2. Data Model Additions (`logistic/models.py`)
- `SiteConfiguration`: `mapbox_access_token`, `mapbox_style`
- `Shipment`: `origin_lat`, `origin_lng`, `destination_lat`, `destination_lng`, `current_lat`, `current_lng`, `distance_km`, `progress_pct`
- `ShipmentHistory`: `latitude`, `longitude`
- `Vehicle`: `current_lat`, `current_lng`, `heading_deg`, `speed_kmh`

## 3. Surfaces Integrated
1. **Consumer Track Shipment (`/shipment`)**: Interactive live route map, pulsing cargo marker, completed vs. remaining corridor polyline, distance/ETA telemetry overlay, style toggle, live movement simulation, and click-to-fly checkpoint timeline.
2. **Admin Fleet & Drivers (`/dashboard/#fleet`)**: Multi-unit Live Fleet Command Map plotting all `Vehicle` units with status rings, fuel/load popups, and instant focus buttons.
3. **Admin Checkpoint & Shipment Creation**: Automatic hub coordinate lookup (`logistic/geo.py`) + manual lat/lng override when logging checkpoints.
4. **Admin Storefront & CMS (`/dashboard/#cms`)**: Live Mapbox token and default map style configuration.
