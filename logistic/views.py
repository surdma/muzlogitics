import json
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from .geo import compute_route_progress, haversine_km, interpolate_point, resolve_coordinates
from .models import FAQ, Shipment, Vehicle


def home(request):
    return render(request, "index.html")


def about(request):
    return render(request, "about.html")


def contact(request):
    return render(request, "contact.html")


def faq(request):
    db_faqs = list(FAQ.objects.all().values("title", "description"))
    return render(request, "faq.html", {"db_faqs_json": json.dumps(db_faqs)})


def service(request):
    return render(request, "service.html")


def shipment(request):
    initial_tracking = request.GET.get("tracking", "").strip().upper()
    initial_mode = request.GET.get("mode", "").strip().upper()

    db_shipments = []
    for item in (
        Shipment.objects.select_related("shipper", "receiver")
        .prefetch_related("packages", "history")
        .order_by("-created_at")[:25]
    ):
        o_lat, o_lng = item.origin_lat, item.origin_lng
        d_lat, d_lng = item.destination_lat, item.destination_lng
        if o_lat == d_lat and o_lng == d_lng:
            o_lat, o_lng = resolve_coordinates(item.origin, (6.5244, 3.3792))
            d_lat, d_lng = resolve_coordinates(item.destination, (9.0765, 7.3986))

        prog = item.progress_pct
        if item.status == "DELIVERED":
            prog = 100
        elif prog <= 15 and item.status == "ENROUTE":
            prog = 64

        c_lat, c_lng = item.current_lat, item.current_lng
        if item.status == "DELIVERED":
            c_lat, c_lng = d_lat, d_lng
        elif c_lat == o_lat and c_lng == o_lng and prog > 15:
            c_lat, c_lng = interpolate_point(o_lat, o_lng, d_lat, d_lng, prog / 100.0)

        dist = item.distance_km or haversine_km(o_lat, o_lng, d_lat, d_lng)
        _, remaining_km = compute_route_progress(o_lat, o_lng, c_lat, c_lng, d_lat, d_lng)
        if item.status == "DELIVERED":
            remaining_km = 0.0

        db_shipments.append(
            {
                "tracking_number": item.tracking_number,
                "carrier_reference_no": item.carrier_reference_no,
                "origin": item.origin,
                "destination": item.destination,
                "origin_lat": o_lat,
                "origin_lng": o_lng,
                "destination_lat": d_lat,
                "destination_lng": d_lng,
                "current_lat": c_lat,
                "current_lng": c_lng,
                "distance_km": dist,
                "remaining_km": remaining_km,
                "progress": prog,
                "weight": item.weight,
                "product": item.product,
                "total_freight": str(item.total_freight),
                "package_count": item.package_count,
                "carrier": item.carrier,
                "shipment_mode": item.shipment_mode,
                "status": item.status,
                "payment_mode": item.payment_mode,
                "shipper": item.shipper.name,
                "receiver": item.receiver.name,
                "expected_delivery_date": item.expected_delivery_date.strftime("%b %d, %Y %H:%M")
                if item.expected_delivery_date
                else "",
                "departure_on": item.departure_on.strftime("%b %d, %Y %H:%M")
                if item.departure_on
                else "",
                "pick_up_on": item.pick_up_on.strftime("%b %d, %Y")
                if item.pick_up_on
                else "",
                "comments": item.comments or "",
                "history": [
                    {
                        "timestamp": h.timestamp.strftime("%b %d, %Y · %H:%M"),
                        "location": h.location,
                        "status": h.status,
                        "updated_by": h.updated_by,
                        "remarks": h.remarks or "",
                        "lat": h.latitude if h.latitude is not None else resolve_coordinates(h.location, (c_lat, c_lng))[0],
                        "lng": h.longitude if h.longitude is not None else resolve_coordinates(h.location, (c_lat, c_lng))[1],
                    }
                    for h in item.history.order_by("-timestamp")
                ],
            }
        )

    db_vehicles = [
        {
            "unit": v.unit_code,
            "mode": v.mode,
            "vehicle": v.vehicle_type,
            "corridor": v.assigned_corridor,
            "checkpoint": v.last_checkpoint,
            "load": v.utilization_pct,
            "fuel": v.fuel_level_pct,
            "status": v.status,
            "lat": v.current_lat,
            "lng": v.current_lng,
            "speed_kmh": v.speed_kmh,
        }
        for v in Vehicle.objects.order_by("unit_code")
    ]

    return render(
        request,
        "shipment.html",
        {
            "initial_tracking": initial_tracking,
            "initial_mode": initial_mode,
            "db_shipments_json": json.dumps(db_shipments),
            "db_vehicles_json": json.dumps(db_vehicles),
        },
    )


def privacy(request):
    return render(request, "privacy.html")


def terms(request):
    return render(request, "terms.html")


def api_public_track(request, tracking_number):
    """Public read-only live telemetry endpoint for consumer auto-refresh."""
    item = (
        Shipment.objects.select_related("shipper", "receiver")
        .prefetch_related("history")
        .filter(tracking_number__iexact=tracking_number.strip())
        .first()
    )
    if not item:
        return JsonResponse({"error": "Not found"}, status=404)

    _, remaining_km = compute_route_progress(
        item.origin_lat,
        item.origin_lng,
        item.current_lat,
        item.current_lng,
        item.destination_lat,
        item.destination_lng,
    )
    if item.status == "DELIVERED":
        remaining_km = 0.0

    return JsonResponse(
        {
            "tracking_number": item.tracking_number,
            "status": item.status,
            "current_lat": item.current_lat,
            "current_lng": item.current_lng,
            "distance_km": item.distance_km,
            "remaining_km": remaining_km,
            "progress": 100 if item.status == "DELIVERED" else item.progress_pct,
            "history": [
                {
                    "timestamp": h.timestamp.strftime("%b %d, %Y · %H:%M"),
                    "location": h.location,
                    "status": h.status,
                    "updated_by": h.updated_by,
                    "remarks": h.remarks or "",
                    "lat": h.latitude,
                    "lng": h.longitude,
                }
                for h in item.history.order_by("-timestamp")
            ],
        }
    )
