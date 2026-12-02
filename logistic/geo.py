import json
import math
from urllib.parse import urlencode
from urllib.request import Request, urlopen

# Expanded fallback hub/port/airport coordinate directory (lat, lng)
HUB_COORDINATES = {
    "lagos": (6.5244, 3.3792),
    "los": (6.5774, 3.3212),
    "ikeja": (6.6018, 3.3515),
    "apapa": (6.4488, 3.3590),
    "tin can": (6.4335, 3.3422),
    "victoria island": (6.4281, 3.4219),
    "lekki": (6.4698, 3.5852),
    "abuja": (9.0765, 7.3986),
    "wuse": (9.0765, 7.4796),
    "lokoja": (7.8023, 6.7333),
    "kano": (12.0022, 8.5920),
    "port harcourt": (4.8156, 7.0498),
    "ibadan": (7.3775, 3.9470),
    "benin": (6.3350, 5.6037),
    "enugu": (6.4584, 7.5464),
    "london": (51.4700, -0.4543),
    "lhr": (51.4700, -0.4543),
    "manchester": (53.4808, -2.2426),
    "rotterdam": (51.9244, 4.4777),
    "rtm": (51.9244, 4.4777),
    "dubai": (25.2532, 55.3657),
    "dxb": (25.2532, 55.3657),
    "new york": (40.6413, -73.7781),
    "jfk": (40.6413, -73.7781),
    "houston": (29.7604, -95.3698),
    "accra": (5.6037, -0.1870),
    "nairobi": (-1.2921, 36.8219),
    "johannesburg": (-26.1367, 28.2411),
    "shanghai": (31.2304, 121.4737),
    "antwerp": (51.2194, 4.4025),
}


def haversine_km(lat1, lng1, lat2, lng2):
    """Great-circle distance in kilometers between two lat/lng points."""
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = math.sin(dlat / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlng / 2) ** 2
    return round(2 * r * math.asin(math.sqrt(a)), 1)


def interpolate_point(lat1, lng1, lat2, lng2, fraction):
    f = max(0.0, min(1.0, float(fraction)))
    return (
        round(lat1 + (lat2 - lat1) * f, 5),
        round(lng1 + (lng2 - lng1) * f, 5),
    )


def compute_route_progress(o_lat, o_lng, c_lat, c_lng, d_lat, d_lng):
    """Compute true geospatial progress % and remaining distance from origin, current, and destination."""
    total_km = haversine_km(o_lat, o_lng, d_lat, d_lng)
    remaining_km = haversine_km(c_lat, c_lng, d_lat, d_lng)
    if total_km <= 0.1:
        return 100, 0.0
    covered = max(0.0, total_km - remaining_km)
    pct = int(round(max(2.0, min(99.0, (covered / total_km) * 100.0))))
    if remaining_km < 1.5:
        pct = 100
    return pct, remaining_km


def search_places(query, mapbox_token="", limit=5):
    """Search real-world addresses/cities/ports via Mapbox Geocoding v6 with local hub fallback."""
    q = (query or "").strip()
    if len(q) < 2:
        return []

    results = []
    if mapbox_token and mapbox_token.startswith("pk."):
        try:
            params = urlencode({"q": q, "limit": limit, "access_token": mapbox_token})
            url = f"https://api.mapbox.com/search/geocode/v6/forward?{params}"
            req = Request(url, headers={"User-Agent": "OnTheGo-Logistics/1.0"})
            with urlopen(req, timeout=4) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            for feat in data.get("features", []):
                coords = feat.get("geometry", {}).get("coordinates", [])
                props = feat.get("properties", {})
                if len(coords) >= 2:
                    results.append(
                        {
                            "label": props.get("full_address") or props.get("name") or q,
                            "short_name": props.get("name") or q,
                            "lng": round(float(coords[0]), 6),
                            "lat": round(float(coords[1]), 6),
                            "source": "mapbox",
                        }
                    )
            if results:
                return results
        except Exception:
            pass

    # Fallback: match local hub directory so offline / no-token environments still return accurate hubs
    lowered = q.lower()
    for key, (lat, lng) in HUB_COORDINATES.items():
        if lowered in key or key in lowered:
            results.append(
                {
                    "label": key.title(),
                    "short_name": key.title(),
                    "lat": lat,
                    "lng": lng,
                    "source": "hub_directory",
                }
            )
            if len(results) >= limit:
                break
    return results


def resolve_coordinates(location_name, fallback=(6.5244, 3.3792), mapbox_token=""):
    """Resolve a location name accurately using Mapbox Geocoding v6 first, then hub directory."""
    if not location_name:
        return fallback

    if mapbox_token and mapbox_token.startswith("pk."):
        matches = search_places(location_name, mapbox_token=mapbox_token, limit=1)
        if matches:
            return (matches[0]["lat"], matches[0]["lng"])

    lowered = location_name.strip().lower()
    for key, coords in HUB_COORDINATES.items():
        if key in lowered:
            return coords
    return fallback


def fetch_road_distance_km(o_lat, o_lng, d_lat, d_lng, mapbox_token=""):
    """Fetch true road driving distance (km) from Mapbox Directions API, falling back to Haversine."""
    if mapbox_token and mapbox_token.startswith("pk."):
        try:
            url = (
                f"https://api.mapbox.com/directions/v5/mapbox/driving/"
                f"{o_lng},{o_lat};{d_lng},{d_lat}?overview=false&access_token={mapbox_token}"
            )
            req = Request(url, headers={"User-Agent": "OnTheGo-Logistics/1.0"})
            with urlopen(req, timeout=4) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            meters = data.get("routes", [{}])[0].get("distance")
            if meters:
                return round(float(meters) / 1000.0, 1)
        except Exception:
            pass
    return haversine_km(o_lat, o_lng, d_lat, d_lng)
