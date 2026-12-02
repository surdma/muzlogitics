import csv
import json
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.db.models import Count
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from .geo import (
    compute_route_progress,
    fetch_road_distance_km,
    haversine_km,
    interpolate_point,
    resolve_coordinates,
    search_places,
)
from .models import (
    AuditLog,
    DispatchMessage,
    Driver,
    DriverStatus,
    Expense,
    ExpenseCategory,
    FAQ,
    Invoice,
    InvoiceStatus,
    LocationPoint,
    Package,
    PaymentMode,
    Receiver,
    Shipment,
    ShipmentHistory,
    ShipmentMode,
    ShipmentStatus,
    Shipper,
    SiteConfiguration,
    Vehicle,
    VehicleStatus,
)


def _is_authorized_staff(request):
    return request.user.is_authenticated and request.user.is_staff


def _get_effective_mapbox_token(cfg=None):
    if cfg is None:
        cfg = SiteConfiguration.get_solo()
    raw = (cfg.mapbox_access_token or "").strip() or getattr(settings, "MAPBOX_ACCESS_TOKEN", "")
    return raw if raw.startswith("pk.") else ""


def _log_audit(request, action, target, details=""):
    actor = request.user.username if request.user.is_authenticated else "system"
    AuditLog.objects.create(actor=actor, action=action, target=str(target)[:120], details=details)


def _serialize_invoice(inv):
    return {
        "id": inv.id,
        "invoice_number": inv.invoice_number,
        "shipment_id": inv.shipment_id,
        "tracking_number": inv.shipment.tracking_number,
        "shipper_name": inv.shipment.shipper.name,
        "receiver_name": inv.shipment.receiver.name,
        "subtotal": float(inv.subtotal),
        "fuel_surcharge": float(inv.fuel_surcharge),
        "insurance_fee": float(inv.insurance_fee),
        "tax_amount": float(inv.tax_amount),
        "total_amount": float(inv.total_amount),
        "amount_paid": float(inv.amount_paid),
        "balance_due": round(inv.balance_due, 2),
        "status": inv.status,
        "due_date": inv.due_date.strftime("%b %d, %Y") if inv.due_date else "—",
        "paid_at": inv.paid_at.strftime("%b %d, %Y · %H:%M") if inv.paid_at else "",
        "payment_method": inv.payment_method,
        "notes": inv.notes,
        "created_at": inv.created_at.strftime("%b %d, %Y"),
    }


def _serialize_shipment(item):
    inv = getattr(item, "invoice", None)
    return {
        "id": item.id,
        "tracking_number": item.tracking_number,
        "carrier_reference_no": item.carrier_reference_no,
        "shipper_id": item.shipper_id,
        "shipper_name": item.shipper.name,
        "shipper_phone": item.shipper.phone,
        "shipper_address": item.shipper.address,
        "receiver_id": item.receiver_id,
        "receiver_name": item.receiver.name,
        "receiver_phone": item.receiver.phone,
        "receiver_address": item.receiver.address,
        "origin": item.origin,
        "destination": item.destination,
        "origin_lat": item.origin_lat,
        "origin_lng": item.origin_lng,
        "destination_lat": item.destination_lat,
        "destination_lng": item.destination_lng,
        "current_lat": item.current_lat,
        "current_lng": item.current_lng,
        "distance_km": item.distance_km,
        "progress_pct": item.progress_pct,
        "weight": float(item.weight),
        "product": item.product,
        "total_freight": float(item.total_freight),
        "package_count": item.package_count,
        "carrier": item.carrier,
        "shipment_mode": item.shipment_mode,
        "quantity": item.quantity,
        "status": item.status,
        "payment_mode": item.payment_mode,
        "expected_delivery_date": item.expected_delivery_date.strftime("%b %d, %Y %H:%M")
        if item.expected_delivery_date
        else "",
        "departure_on": item.departure_on.strftime("%b %d, %Y %H:%M")
        if item.departure_on
        else "",
        "pick_up_on": item.pick_up_on.strftime("%b %d, %Y")
        if item.pick_up_on
        else "",
        "created_at": item.created_at.strftime("%b %d, %Y"),
        "comments": item.comments or "",
        "invoice_id": inv.id if inv else None,
        "invoice_number": inv.invoice_number if inv else None,
        "invoice_status": inv.status if inv else None,
        "vehicle_code": item.assigned_vehicle.unit_code if item.assigned_vehicle else "Unassigned",
        "driver_name": item.assigned_driver.full_name if item.assigned_driver else "Unassigned",
        "driver_kyc_status": item.assigned_driver.kyc_status if item.assigned_driver else "",
        "container_no": item.container_no or (item.assigned_vehicle.container_number if item.assigned_vehicle else ""),
        "seal_no": item.seal_no or (item.assigned_vehicle.seal_number if item.assigned_vehicle else ""),
        "detail_url": f"/dashboard/shipments/{item.tracking_number}/",
        "history": [
            {
                "id": h.id,
                "timestamp": h.timestamp.strftime("%b %d, %Y · %H:%M"),
                "location": h.location,
                "status": h.status,
                "updated_by": h.updated_by,
                "remarks": h.remarks or "",
            }
            for h in item.history.order_by("-timestamp")
        ],
    }


def _serialize_vehicle(v):
    primary_driver = v.drivers.first()
    active_sh = v.shipments.exclude(status=ShipmentStatus.DELIVERED).order_by("-created_at").first() or v.shipments.order_by("-created_at").first()
    return {
        "id": v.id,
        "unit_code": v.unit_code,
        "mode": v.mode,
        "vehicle_type": v.vehicle_type,
        "registration_no": v.registration_no,
        "container_number": v.container_number,
        "seal_number": v.seal_number,
        "tare_weight_kg": float(v.tare_weight_kg),
        "capacity_kg": float(v.capacity_kg),
        "current_load_kg": float(v.current_load_kg),
        "utilization_pct": v.utilization_pct,
        "assigned_corridor": v.assigned_corridor,
        "last_checkpoint": v.last_checkpoint,
        "fuel_level_pct": v.fuel_level_pct,
        "status": v.status,
        "current_lat": v.current_lat,
        "current_lng": v.current_lng,
        "heading_deg": v.heading_deg,
        "speed_kmh": v.speed_kmh,
        "driver_name": primary_driver.full_name if primary_driver else "Unassigned",
        "driver_phone": primary_driver.phone if primary_driver else "—",
        "driver_kyc": primary_driver.kyc_status if primary_driver else "PENDING",
        "driver_license": primary_driver.license_number if primary_driver else "—",
        "active_tracking": active_sh.tracking_number if active_sh else "",
        "active_shipment_url": f"/dashboard/shipments/{active_sh.tracking_number}/" if active_sh else "",
        "active_cargo": active_sh.product if active_sh else "Awaiting dispatch",
    }


def _serialize_driver(d):
    return {
        "id": d.id,
        "full_name": d.full_name,
        "phone": d.phone,
        "email": d.email,
        "license_number": d.license_number,
        "license_expiry": d.license_expiry.strftime("%b %d, %Y") if d.license_expiry else "—",
        "national_id_type": d.national_id_type,
        "national_id_number": d.national_id_number or "—",
        "kyc_status": d.kyc_status,
        "guarantor_name": d.guarantor_name or "—",
        "guarantor_phone": d.guarantor_phone or "—",
        "home_address": d.home_address or "—",
        "vehicle_code": d.assigned_vehicle.unit_code if d.assigned_vehicle else "Unassigned",
        "status": d.status,
        "completed_runs": d.completed_runs,
    }


def _serialize_expense(e):
    return {
        "id": e.id,
        "category": e.category,
        "category_label": e.get_category_display(),
        "vendor": e.vendor,
        "amount": float(e.amount),
        "reference": e.reference,
        "vehicle_code": e.vehicle.unit_code if e.vehicle else "General Ops",
        "shipment_tracking": e.shipment.tracking_number if e.shipment else "—",
        "incurred_on": e.incurred_on.strftime("%b %d, %Y"),
        "notes": e.notes,
    }


def _serialize_message(m):
    return {
        "id": m.id,
        "channel": m.channel,
        "sender_name": m.sender_name,
        "sender_role": m.sender_role,
        "shipment_ref": m.shipment_ref,
        "body": m.body,
        "priority": m.priority,
        "timestamp": m.created_at.strftime("%b %d · %H:%M"),
    }


def _serialize_site_config(cfg):
    return {
        "brand_name": cfg.brand_name,
        "brand_tagline": cfg.brand_tagline,
        "logo_url": cfg.logo_url,
        "announcement_enabled": cfg.announcement_enabled,
        "announcement_text": cfg.announcement_text,
        "hero_eyebrow": cfg.hero_eyebrow,
        "hero_headline_line1": cfg.hero_headline_line1,
        "hero_headline_line2": cfg.hero_headline_line2,
        "hero_subtitle": cfg.hero_subtitle,
        "hero_cta_primary": cfg.hero_cta_primary,
        "hero_cta_secondary": cfg.hero_cta_secondary,
        "contact_email": cfg.contact_email,
        "contact_phone": cfg.contact_phone,
        "hub_address": cfg.hub_address,
        "instagram_url": cfg.instagram_url,
        "default_currency": cfg.default_currency,
        "currency_symbol": cfg.currency_symbol,
        "rate_near_region": float(cfg.rate_near_region),
        "rate_domestic": float(cfg.rate_domestic),
        "rate_international": float(cfg.rate_international),
        "pickup_fee": float(cfg.pickup_fee),
        "per_kg_domestic": float(cfg.per_kg_domestic),
        "per_kg_international": float(cfg.per_kg_international),
        "fragile_fee": float(cfg.fragile_fee),
        "express_domestic_fee": float(cfg.express_domestic_fee),
        "express_intl_fee": float(cfg.express_intl_fee),
        "insurance_fee": float(cfg.insurance_fee),
        "packaging_fee": float(cfg.packaging_fee),
        "default_tax_rate": float(cfg.default_tax_rate),
        "default_fuel_surcharge_pct": float(cfg.default_fuel_surcharge_pct),
        "invoice_terms_days": int(cfg.invoice_terms_days),
        "mapbox_access_token": cfg.mapbox_access_token,
        "mapbox_style": cfg.mapbox_style,
    }


def _ensure_invoice_for_shipment(shipment, cfg):
    if hasattr(shipment, "invoice"):
        return shipment.invoice
    subtotal = Decimal(str(shipment.total_freight))
    fuel = (subtotal * Decimal(str(cfg.default_fuel_surcharge_pct)) / Decimal("100")).quantize(Decimal("0.01"))
    taxable = subtotal + fuel
    tax = (taxable * Decimal(str(cfg.default_tax_rate)) / Decimal("100")).quantize(Decimal("0.01"))
    total = (taxable + tax).quantize(Decimal("0.01"))
    is_paid = shipment.status == ShipmentStatus.DELIVERED
    return Invoice.objects.create(
        shipment=shipment,
        subtotal=subtotal,
        fuel_surcharge=fuel,
        insurance_fee=Decimal("0.00"),
        tax_amount=tax,
        total_amount=total,
        amount_paid=total if is_paid else Decimal("0.00"),
        status=InvoiceStatus.PAID if is_paid else InvoiceStatus.UNPAID,
        due_date=(timezone.now() + timedelta(days=cfg.invoice_terms_days)).date(),
        paid_at=timezone.now() if is_paid else None,
        payment_method=shipment.payment_mode,
    )


# =============================================================================
# AUTHENTICATION VIEWS (STRICT STAFF RBAC)
# =============================================================================
def dashboard_login(request):
    if _is_authorized_staff(request):
        return redirect("dashboard_console")

    error = ""
    username = ""
    next_url = request.GET.get("next") or request.POST.get("next") or "/dashboard/"

    if request.method == "POST":
        username = (request.POST.get("username") or "").strip()
        password = request.POST.get("password") or ""
        user = authenticate(request, username=username, password=password)
        if user is None:
            error = "Invalid username or password. Check your staff credentials."
        elif not user.is_active or not user.is_staff:
            error = "Your account does not have staff operations access."
        else:
            login(request, user)
            _log_audit(request, "SIGN_IN", user.username, "Authenticated into Command Console.")
            if not next_url.startswith("/"):
                next_url = "/dashboard/"
            return redirect(next_url)

    return render(
        request,
        "dashboard/login.html",
        {"error": error, "username": username, "next": next_url},
    )


@require_POST
def dashboard_logout(request):
    if request.user.is_authenticated:
        _log_audit(request, "SIGN_OUT", request.user.username, "Ended operations session.")
    logout(request)
    return redirect("dashboard_login")


# =============================================================================
# MAIN ENTERPRISE OPERATIONS CONSOLE
# =============================================================================
def dashboard_console(request):
    if not _is_authorized_staff(request):
        return redirect(f"/dashboard/login/?next={request.path}")

    cfg = SiteConfiguration.get_solo()

    shipments_qs = (
        Shipment.objects.select_related("shipper", "receiver", "invoice")
        .prefetch_related("history")
        .order_by("-created_at")
    )
    for s in shipments_qs:
        if not hasattr(s, "invoice"):
            _ensure_invoice_for_shipment(s, cfg)

    shipments_qs = (
        Shipment.objects.select_related("shipper", "receiver", "invoice", "assigned_vehicle", "assigned_driver")
        .prefetch_related("history")
        .order_by("-created_at")
    )
    shipments_data = [_serialize_shipment(s) for s in shipments_qs]
    invoices_data = [
        _serialize_invoice(inv)
        for inv in Invoice.objects.select_related("shipment__shipper", "shipment__receiver").order_by("-created_at")
    ]
    expenses_data = [
        _serialize_expense(e)
        for e in Expense.objects.select_related("vehicle", "shipment").order_by("-incurred_on", "-created_at")
    ]
    vehicles_data = [_serialize_vehicle(v) for v in Vehicle.objects.prefetch_related("drivers", "shipments").order_by("unit_code")]
    drivers_data = [_serialize_driver(d) for d in Driver.objects.select_related("assigned_vehicle").order_by("full_name")]
    messages_data = [_serialize_message(m) for m in DispatchMessage.objects.order_by("-created_at")[:80]][::-1]

    shippers_data = [
        {
            "id": sh.id,
            "name": sh.name,
            "phone": sh.phone,
            "address": sh.address,
            "shipment_count": sh.shipment_count,
            "created_at": sh.created_at.strftime("%b %d, %Y"),
        }
        for sh in Shipper.objects.annotate(shipment_count=Count("shipment")).order_by("-created_at")
    ]
    receivers_data = [
        {
            "id": rc.id,
            "name": rc.name,
            "phone": rc.phone,
            "address": rc.address,
            "shipment_count": rc.shipment_count,
            "created_at": rc.created_at.strftime("%b %d, %Y"),
        }
        for rc in Receiver.objects.annotate(shipment_count=Count("shipment")).order_by("-created_at")
    ]

    User = get_user_model()
    staff_data = [
        {
            "id": u.id,
            "username": u.username,
            "email": u.email or "—",
            "role": "Superuser" if u.is_superuser else ("Staff Operator" if u.is_staff else "User"),
            "is_active": u.is_active,
            "last_login": u.last_login.strftime("%b %d, %Y · %H:%M") if u.last_login else "Never",
        }
        for u in User.objects.order_by("-is_superuser", "username")[:30]
    ]

    faqs_data = [
        {
            "id": f.id,
            "title": f.title,
            "description": f.description,
            "updated_at": f.updated_at.strftime("%b %d, %Y"),
        }
        for f in FAQ.objects.order_by("-updated_at")
    ]

    audit_data = [
        {
            "id": a.id,
            "actor": a.actor,
            "action": a.action,
            "target": a.target,
            "details": a.details,
            "timestamp": a.created_at.strftime("%b %d, %Y · %H:%M"),
        }
        for a in AuditLog.objects.order_by("-created_at")[:60]
    ]

    payload = {
        "shipments": shipments_data,
        "invoices": invoices_data,
        "expenses": expenses_data,
        "vehicles": vehicles_data,
        "drivers": drivers_data,
        "messages": messages_data,
        "shippers": shippers_data,
        "receivers": receivers_data,
        "staff": staff_data,
        "faqs": faqs_data,
        "audit_logs": audit_data,
        "site_config": _serialize_site_config(cfg),
        "operator_name": request.user.username,
        "operator_role": "Superuser" if request.user.is_superuser else "Staff Operator",
    }

    return render(
        request,
        "dashboard/console.html",
        {"console_data_json": json.dumps(payload)},
    )


# =============================================================================
# SHIPMENT & CHECKPOINT APIs
# =============================================================================
@require_POST
def api_create_shipment(request):
    if not _is_authorized_staff(request):
        return JsonResponse({"error": "Authentication required."}, status=403)
    try:
        data = json.loads(request.body.decode("utf-8"))
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON body."}, status=400)

    shipper_id = data.get("shipper_id")
    receiver_id = data.get("receiver_id")

    if shipper_id:
        shipper = get_object_or_404(Shipper, pk=shipper_id)
    else:
        shipper_name = (data.get("shipper_name") or "").strip()
        if not shipper_name:
            return JsonResponse({"error": "Select an existing shipper or enter a new shipper name."}, status=400)
        shipper = Shipper.objects.create(
            name=shipper_name,
            phone=(data.get("shipper_phone") or "+234 800 000 0000").strip(),
            address=(data.get("shipper_address") or data.get("origin") or "Origin Hub").strip(),
        )

    if receiver_id:
        receiver = get_object_or_404(Receiver, pk=receiver_id)
    else:
        receiver_name = (data.get("receiver_name") or "").strip()
        if not receiver_name:
            return JsonResponse({"error": "Select an existing receiver or enter a new receiver name."}, status=400)
        receiver = Receiver.objects.create(
            name=receiver_name,
            phone=(data.get("receiver_phone") or "+234 800 000 0000").strip(),
            address=(data.get("receiver_address") or data.get("destination") or "Destination Hub").strip(),
        )

    origin = (data.get("origin") or "").strip()
    destination = (data.get("destination") or "").strip()
    product = (data.get("product") or "").strip()
    if not origin or not destination or not product:
        return JsonResponse({"error": "Origin, destination, and cargo description are required."}, status=400)

    mode = (data.get("shipment_mode") or ShipmentMode.AIR).upper()
    if mode not in ShipmentMode.values:
        mode = ShipmentMode.AIR

    payment_mode = (data.get("payment_mode") or PaymentMode.ONLINE).upper()
    if payment_mode not in PaymentMode.values:
        payment_mode = PaymentMode.ONLINE

    status = (data.get("status") or ShipmentStatus.PENDING).upper()
    if status not in ShipmentStatus.values:
        status = ShipmentStatus.PENDING

    try:
        weight = max(0.1, float(data.get("weight") or 1.0))
        total_freight = Decimal(str(data.get("total_freight") or "50.00"))
        package_count = max(1, int(data.get("package_count") or 1))
    except (ValueError, InvalidOperation):
        return JsonResponse({"error": "Weight, package count, and total freight must be valid numbers."}, status=400)

    now = timezone.now()
    eta_days = int(data.get("eta_days") or 3)
    cfg = SiteConfiguration.get_solo()
    mb_token = _get_effective_mapbox_token(cfg)

    if data.get("origin_lat") not in (None, "") and data.get("origin_lng") not in (None, ""):
        o_lat, o_lng = float(data["origin_lat"]), float(data["origin_lng"])
    else:
        o_lat, o_lng = resolve_coordinates(origin, (6.5244, 3.3792), mapbox_token=mb_token)

    if data.get("destination_lat") not in (None, "") and data.get("destination_lng") not in (None, ""):
        d_lat, d_lng = float(data["destination_lat"]), float(data["destination_lng"])
    else:
        d_lat, d_lng = resolve_coordinates(destination, (9.0765, 7.3986), mapbox_token=mb_token)

    dist_km = (
        fetch_road_distance_km(o_lat, o_lng, d_lat, d_lng, mapbox_token=mb_token)
        if mode == ShipmentMode.LAND
        else haversine_km(o_lat, o_lng, d_lat, d_lng)
    )
    prog = 100 if status == ShipmentStatus.DELIVERED else (15 if status == ShipmentStatus.ENROUTE else 5)
    c_lat, c_lng = (d_lat, d_lng) if status == ShipmentStatus.DELIVERED else (o_lat, o_lng)

    shipment = Shipment.objects.create(
        shipper=shipper,
        receiver=receiver,
        origin=origin,
        destination=destination,
        origin_lat=o_lat,
        origin_lng=o_lng,
        destination_lat=d_lat,
        destination_lng=d_lng,
        current_lat=c_lat,
        current_lng=c_lng,
        distance_km=dist_km,
        progress_pct=prog,
        weight=weight,
        product=product,
        total_freight=total_freight,
        package_count=package_count,
        carrier=(data.get("carrier") or "On the Go Fleet Dispatch").strip(),
        shipment_mode=mode,
        quantity=package_count,
        status=status,
        payment_mode=payment_mode,
        pick_up_on=now,
        departure_on=now + timedelta(hours=2),
        expected_delivery_date=now + timedelta(days=max(1, eta_days)),
        comments=(data.get("comments") or "").strip(),
    )

    ShipmentHistory.objects.create(
        shipment=shipment,
        location=origin,
        status=status,
        updated_by=request.user.username,
        remarks=f"Consignment logged at intake ({mode} Freight · {weight} kg).",
        latitude=o_lat,
        longitude=o_lng,
    )
    invoice = _ensure_invoice_for_shipment(shipment, cfg)
    _log_audit(request, "CREATE_SHIPMENT", shipment.tracking_number, f"{origin} → {destination} ({mode})")

    return JsonResponse(
        {
            "shipment": _serialize_shipment(shipment),
            "invoice": _serialize_invoice(invoice),
        },
        status=201,
    )


@require_POST
def api_add_checkpoint(request, pk):
    if not _is_authorized_staff(request):
        return JsonResponse({"error": "Authentication required."}, status=403)

    shipment = get_object_or_404(Shipment.objects.select_related("shipper", "receiver", "invoice"), pk=pk)
    if shipment.status == ShipmentStatus.DELIVERED:
        return JsonResponse({"error": "Delivered shipments are locked automatically."}, status=400)

    try:
        data = json.loads(request.body.decode("utf-8"))
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON body."}, status=400)

    location = (data.get("location") or "").strip()
    new_status = (data.get("status") or shipment.status).upper()
    remarks = (data.get("remarks") or "").strip()
    if not location:
        return JsonResponse({"error": "Enter the checkpoint location."}, status=400)
    if new_status not in ShipmentStatus.values:
        return JsonResponse({"error": "Invalid shipment status."}, status=400)

    mb_token = _get_effective_mapbox_token()
    if data.get("latitude") not in (None, "") and data.get("longitude") not in (None, ""):
        cp_lat, cp_lng = float(data["latitude"]), float(data["longitude"])
    else:
        cp_lat, cp_lng = resolve_coordinates(
            location, (shipment.current_lat, shipment.current_lng), mapbox_token=mb_token
        )

    ShipmentHistory.objects.create(
        shipment=shipment,
        location=location,
        status=new_status,
        updated_by=(data.get("updated_by") or request.user.username).strip(),
        remarks=remarks or f"Status updated to {new_status} at {location}.",
        latitude=cp_lat,
        longitude=cp_lng,
    )
    shipment.status = new_status
    shipment.current_lat = shipment.destination_lat if new_status == ShipmentStatus.DELIVERED else cp_lat
    shipment.current_lng = shipment.destination_lng if new_status == ShipmentStatus.DELIVERED else cp_lng
    if new_status == ShipmentStatus.DELIVERED:
        shipment.progress_pct = 100
        shipment.expected_delivery_date = timezone.now()
    else:
        real_pct, _ = compute_route_progress(
            shipment.origin_lat,
            shipment.origin_lng,
            shipment.current_lat,
            shipment.current_lng,
            shipment.destination_lat,
            shipment.destination_lng,
        )
        shipment.progress_pct = real_pct
    shipment.save(update_fields=["status", "current_lat", "current_lng", "progress_pct", "expected_delivery_date", "updated_at"])
    _log_audit(request, "LOG_CHECKPOINT", shipment.tracking_number, f"{new_status} @ {location}")

    return JsonResponse({"shipment": _serialize_shipment(shipment)})


@require_POST
def api_delete_shipment(request, pk):
    if not _is_authorized_staff(request):
        return JsonResponse({"error": "Authentication required."}, status=403)

    shipment = get_object_or_404(Shipment, pk=pk)
    if shipment.status == ShipmentStatus.DELIVERED:
        return JsonResponse({"error": "Delivered records are locked and cannot be deleted."}, status=400)
    code = shipment.tracking_number
    shipment.delete()
    _log_audit(request, "DELETE_SHIPMENT", code, "Removed pending/enroute shipment.")
    return JsonResponse({"deleted": pk})


# =============================================================================
# FINANCE: INVOICE PAYMENTS & EXPENSES APIs
# =============================================================================
@require_POST
def api_record_invoice_payment(request, pk):
    if not _is_authorized_staff(request):
        return JsonResponse({"error": "Authentication required."}, status=403)
    invoice = get_object_or_404(Invoice.objects.select_related("shipment__shipper", "shipment__receiver"), pk=pk)
    try:
        data = json.loads(request.body.decode("utf-8"))
        amount = Decimal(str(data.get("amount") or invoice.balance_due))
    except (json.JSONDecodeError, InvalidOperation):
        return JsonResponse({"error": "Enter a valid payment amount."}, status=400)

    if amount <= 0:
        return JsonResponse({"error": "Payment amount must be greater than zero."}, status=400)

    invoice.amount_paid = min(invoice.total_amount, invoice.amount_paid + amount)
    invoice.payment_method = (data.get("payment_method") or invoice.payment_method).upper()
    if invoice.amount_paid >= invoice.total_amount:
        invoice.status = InvoiceStatus.PAID
        invoice.paid_at = timezone.now()
    else:
        invoice.status = InvoiceStatus.PARTIAL
    if data.get("notes"):
        invoice.notes = str(data.get("notes")).strip()
    invoice.save()
    _log_audit(request, "RECORD_PAYMENT", invoice.invoice_number, f"Paid {amount} via {invoice.payment_method}")
    return JsonResponse({"invoice": _serialize_invoice(invoice)})


@require_POST
def api_create_expense(request):
    if not _is_authorized_staff(request):
        return JsonResponse({"error": "Authentication required."}, status=403)
    try:
        data = json.loads(request.body.decode("utf-8"))
        amount = Decimal(str(data.get("amount") or "0"))
    except (json.JSONDecodeError, InvalidOperation):
        return JsonResponse({"error": "Valid expense amount is required."}, status=400)

    vendor = (data.get("vendor") or "").strip()
    category = (data.get("category") or ExpenseCategory.FUEL).upper()
    if not vendor or amount <= 0:
        return JsonResponse({"error": "Vendor name and positive amount are required."}, status=400)
    if category not in ExpenseCategory.values:
        category = ExpenseCategory.FUEL

    vehicle = Vehicle.objects.filter(pk=data.get("vehicle_id")).first() if data.get("vehicle_id") else None
    exp = Expense.objects.create(
        category=category,
        vendor=vendor,
        amount=amount,
        reference=(data.get("reference") or "").strip(),
        vehicle=vehicle,
        notes=(data.get("notes") or "").strip(),
    )
    _log_audit(request, "LOG_EXPENSE", f"{category} · {vendor}", f"Amount {amount}")
    return JsonResponse({"expense": _serialize_expense(exp)}, status=201)


@require_POST
def api_delete_expense(request, pk):
    if not _is_authorized_staff(request):
        return JsonResponse({"error": "Authentication required."}, status=403)
    exp = get_object_or_404(Expense, pk=pk)
    label = f"{exp.category} · {exp.vendor}"
    exp.delete()
    _log_audit(request, "DELETE_EXPENSE", label, "Removed expense entry.")
    return JsonResponse({"deleted": pk})


# =============================================================================
# FLEET: VEHICLES & DRIVERS APIs
# =============================================================================
@require_POST
def api_create_vehicle(request):
    if not _is_authorized_staff(request):
        return JsonResponse({"error": "Authentication required."}, status=403)
    try:
        data = json.loads(request.body.decode("utf-8"))
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON body."}, status=400)

    unit_code = (data.get("unit_code") or "").strip().upper()
    vehicle_type = (data.get("vehicle_type") or "").strip()
    if not unit_code or not vehicle_type:
        return JsonResponse({"error": "Unit code and vehicle type are required."}, status=400)
    if Vehicle.objects.filter(unit_code=unit_code).exists():
        return JsonResponse({"error": f"Unit code {unit_code} already exists."}, status=400)

    mode = (data.get("mode") or ShipmentMode.LAND).upper()
    if mode not in ShipmentMode.values:
        mode = ShipmentMode.LAND

    corridor = (data.get("assigned_corridor") or "Regional Hub Loop").strip()
    v_lat, v_lng = resolve_coordinates(corridor, (6.5244, 3.3792))
    v = Vehicle.objects.create(
        unit_code=unit_code,
        mode=mode,
        vehicle_type=vehicle_type,
        registration_no=(data.get("registration_no") or "").strip().upper(),
        capacity_kg=max(100.0, float(data.get("capacity_kg") or 5000)),
        current_load_kg=max(0.0, float(data.get("current_load_kg") or 0)),
        assigned_corridor=corridor,
        fuel_level_pct=min(100, max(0, int(data.get("fuel_level_pct") or 85))),
        status=VehicleStatus.ACTIVE,
        current_lat=v_lat,
        current_lng=v_lng,
    )
    _log_audit(request, "ADD_VEHICLE", v.unit_code, f"{v.mode} · {v.vehicle_type}")
    return JsonResponse({"vehicle": _serialize_vehicle(v)}, status=201)


@require_POST
def api_update_vehicle(request, pk):
    if not _is_authorized_staff(request):
        return JsonResponse({"error": "Authentication required."}, status=403)
    v = get_object_or_404(Vehicle, pk=pk)
    try:
        data = json.loads(request.body.decode("utf-8"))
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON body."}, status=400)

    if data.get("status") in VehicleStatus.values:
        v.status = data["status"]
    if "assigned_corridor" in data:
        v.assigned_corridor = str(data["assigned_corridor"]).strip()
    if "fuel_level_pct" in data:
        v.fuel_level_pct = min(100, max(0, int(data["fuel_level_pct"])))
    if "current_load_kg" in data:
        v.current_load_kg = max(0.0, float(data["current_load_kg"]))
    if data.get("current_lat") not in (None, "") and data.get("current_lng") not in (None, ""):
        v.current_lat = float(data["current_lat"])
        v.current_lng = float(data["current_lng"])
    if "last_checkpoint" in data and data["last_checkpoint"]:
        v.last_checkpoint = str(data["last_checkpoint"]).strip()
    if "speed_kmh" in data and data["speed_kmh"] != "":
        v.speed_kmh = max(0, int(data["speed_kmh"]))
    v.save()
    _log_audit(request, "UPDATE_VEHICLE", v.unit_code, f"Status: {v.status} · Pos: ({v.current_lat:.4f}, {v.current_lng:.4f})")
    return JsonResponse({"vehicle": _serialize_vehicle(v)})


@require_GET
def api_geo_search(request):
    if not _is_authorized_staff(request):
        return JsonResponse({"error": "Authentication required."}, status=403)
    q = (request.GET.get("q") or "").strip()
    mb_token = _get_effective_mapbox_token()
    results = search_places(q, mapbox_token=mb_token, limit=5)
    return JsonResponse({"results": results})


@require_POST
def api_shipment_telemetry_ping(request, pk):
    if not _is_authorized_staff(request):
        return JsonResponse({"error": "Authentication required."}, status=403)
    shipment = get_object_or_404(Shipment.objects.select_related("shipper", "receiver", "invoice"), pk=pk)
    if shipment.status == ShipmentStatus.DELIVERED:
        return JsonResponse({"error": "Delivered shipments are locked."}, status=400)
    try:
        data = json.loads(request.body.decode("utf-8"))
        lat = float(data["lat"])
        lng = float(data["lng"])
    except (json.JSONDecodeError, KeyError, ValueError, TypeError):
        return JsonResponse({"error": "Valid numeric lat and lng are required."}, status=400)

    real_pct, remaining_km = compute_route_progress(
        shipment.origin_lat,
        shipment.origin_lng,
        lat,
        lng,
        shipment.destination_lat,
        shipment.destination_lng,
    )
    shipment.current_lat = lat
    shipment.current_lng = lng
    shipment.progress_pct = real_pct
    if shipment.status == ShipmentStatus.PENDING:
        shipment.status = ShipmentStatus.ENROUTE
    shipment.save(update_fields=["current_lat", "current_lng", "progress_pct", "status", "updated_at"])

    label = (data.get("location") or f"GPS Ping ({lat:.4f}, {lng:.4f})").strip()
    speed = int(data.get("speed_kmh") or 65)
    LocationPoint.objects.create(
        shipment=shipment,
        vehicle=shipment.assigned_vehicle,
        latitude=lat,
        longitude=lng,
        speed_kmh=speed,
        location_label=label,
        recorded_by=request.user.username,
    )
    if shipment.assigned_vehicle:
        shipment.assigned_vehicle.current_lat = lat
        shipment.assigned_vehicle.current_lng = lng
        shipment.assigned_vehicle.speed_kmh = speed
        shipment.assigned_vehicle.last_checkpoint = label
        shipment.assigned_vehicle.save(update_fields=["current_lat", "current_lng", "speed_kmh", "last_checkpoint", "updated_at"])

    ShipmentHistory.objects.create(
        shipment=shipment,
        location=label,
        status=shipment.status,
        updated_by=request.user.username,
        remarks=f"Live GPS telemetry update · {remaining_km} km remaining to destination.",
        latitude=lat,
        longitude=lng,
    )
    _log_audit(request, "GPS_PING", shipment.tracking_number, f"{lat:.4f}, {lng:.4f} ({real_pct}%)")
    return JsonResponse({"shipment": _serialize_shipment(shipment), "remaining_km": remaining_km})


def dashboard_shipment_detail(request, tracking_number):
    """Dedicated Enterprise Shipment, Container, Driver KYC & GPS Breadcrumb Dossier."""
    if not _is_authorized_staff(request):
        return redirect(f"/dashboard/login/?next={request.path}")

    shipment = get_object_or_404(
        Shipment.objects.select_related(
            "shipper", "receiver", "assigned_vehicle", "assigned_driver", "invoice"
        ).prefetch_related("packages", "history", "location_points"),
        tracking_number__iexact=tracking_number.strip(),
    )
    cfg = SiteConfiguration.get_solo()
    invoice = _ensure_invoice_for_shipment(shipment, cfg)
    _, remaining_km = compute_route_progress(
        shipment.origin_lat,
        shipment.origin_lng,
        shipment.current_lat,
        shipment.current_lng,
        shipment.destination_lat,
        shipment.destination_lng,
    )
    if shipment.status == ShipmentStatus.DELIVERED:
        remaining_km = 0.0

    packages_data = [
        {
            "id": p.id,
            "piece_type": p.piece_type or "Box",
            "description": p.description or shipment.product,
            "quantity": p.quantity,
            "length": float(p.length),
            "width": float(p.width),
            "height": float(p.height),
            "weight": float(p.weight),
            "price": float(p.price.amount),
        }
        for p in shipment.packages.order_by("id")
    ]

    location_points_data = [
        {
            "id": lp.id,
            "lat": lp.latitude,
            "lng": lp.longitude,
            "speed_kmh": lp.speed_kmh,
            "heading_deg": lp.heading_deg,
            "label": lp.location_label,
            "recorded_by": lp.recorded_by,
            "timestamp": lp.created_at.strftime("%b %d, %Y · %H:%M"),
        }
        for lp in shipment.location_points.order_by("-created_at")
    ]

    dossier = {
        "shipment": {**_serialize_shipment(shipment), "remaining_km": remaining_km, "progress": shipment.progress_pct},
        "driver": _serialize_driver(shipment.assigned_driver) if shipment.assigned_driver else None,
        "vehicle": _serialize_vehicle(shipment.assigned_vehicle) if shipment.assigned_vehicle else None,
        "packages": packages_data,
        "location_points": location_points_data,
        "invoice": _serialize_invoice(invoice),
        "site_config": _serialize_site_config(cfg),
        "operator_name": request.user.username,
    }

    return render(
        request,
        "dashboard/shipment_detail.html",
        {"dossier_json": json.dumps(dossier), "shipment_obj": shipment},
    )


@require_POST
def api_add_package(request, pk):
    if not _is_authorized_staff(request):
        return JsonResponse({"error": "Authentication required."}, status=403)
    shipment = get_object_or_404(Shipment, pk=pk)
    if shipment.status == ShipmentStatus.DELIVERED:
        return JsonResponse({"error": "Delivered shipments are locked."}, status=400)
    try:
        data = json.loads(request.body.decode("utf-8"))
        qty = max(1, int(data.get("quantity") or 1))
        weight = max(0.1, float(data.get("weight") or 1.0))
        price = Decimal(str(data.get("price") or "0.00"))
    except (json.JSONDecodeError, ValueError, InvalidOperation):
        return JsonResponse({"error": "Enter valid numeric quantity, weight, and value."}, status=400)

    cfg = SiteConfiguration.get_solo()
    pkg = Package.objects.create(
        shipment=shipment,
        piece_type=(data.get("piece_type") or "Crate").strip(),
        description=(data.get("description") or "Cargo piece").strip(),
        quantity=qty,
        length=float(data.get("length") or 40),
        width=float(data.get("width") or 30),
        height=float(data.get("height") or 30),
        weight=weight,
        price=(price, cfg.default_currency),
    )
    shipment.package_count = sum(p.quantity for p in shipment.packages.all())
    shipment.weight = round(sum(p.weight for p in shipment.packages.all()), 2)
    shipment.save(update_fields=["package_count", "weight", "updated_at"])
    _log_audit(request, "ADD_PACKAGE", shipment.tracking_number, f"{qty}x {pkg.piece_type} ({weight} kg)")

    return JsonResponse(
        {
            "package": {
                "id": pkg.id,
                "piece_type": pkg.piece_type,
                "description": pkg.description,
                "quantity": pkg.quantity,
                "length": float(pkg.length),
                "width": float(pkg.width),
                "height": float(pkg.height),
                "weight": float(pkg.weight),
                "price": float(pkg.price.amount),
            },
            "package_count": shipment.package_count,
            "total_weight": shipment.weight,
        },
        status=201,
    )


@require_POST
def api_create_driver(request):
    if not _is_authorized_staff(request):
        return JsonResponse({"error": "Authentication required."}, status=403)
    try:
        data = json.loads(request.body.decode("utf-8"))
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON body."}, status=400)

    full_name = (data.get("full_name") or "").strip()
    phone = (data.get("phone") or "").strip()
    license_no = (data.get("license_number") or "").strip().upper()
    if not full_name or not phone or not license_no:
        return JsonResponse({"error": "Driver name, phone, and license number are required."}, status=400)
    if Driver.objects.filter(license_number=license_no).exists():
        return JsonResponse({"error": "License number already registered."}, status=400)

    vehicle = Vehicle.objects.filter(pk=data.get("vehicle_id")).first() if data.get("vehicle_id") else None
    d = Driver.objects.create(
        full_name=full_name,
        phone=phone,
        license_number=license_no,
        assigned_vehicle=vehicle,
        status=DriverStatus.ON_DUTY,
    )
    _log_audit(request, "ADD_DRIVER", d.full_name, f"License {d.license_number}")
    return JsonResponse({"driver": _serialize_driver(d)}, status=201)


# =============================================================================
# DISPATCH OPERATIONS CHAT APIs
# =============================================================================
@require_POST
def api_send_chat(request):
    if not _is_authorized_staff(request):
        return JsonResponse({"error": "Authentication required."}, status=403)
    try:
        data = json.loads(request.body.decode("utf-8"))
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON body."}, status=400)

    body = (data.get("body") or "").strip()
    if not body:
        return JsonResponse({"error": "Enter a dispatch message."}, status=400)

    channel = (data.get("channel") or "general").strip().lower()
    priority = (data.get("priority") or "NORMAL").upper()
    if priority not in ("NORMAL", "URGENT"):
        priority = "NORMAL"

    msg = DispatchMessage.objects.create(
        channel=channel,
        sender_name=request.user.username,
        sender_role="Superuser" if request.user.is_superuser else "Dispatcher",
        shipment_ref=(data.get("shipment_ref") or "").strip().upper(),
        body=body,
        priority=priority,
    )
    return JsonResponse({"message": _serialize_message(msg)}, status=201)


# =============================================================================
# ACCOUNTS, FAQ & STOREFRONT CMS APIs
# =============================================================================
@require_POST
def api_create_account(request):
    if not _is_authorized_staff(request):
        return JsonResponse({"error": "Authentication required."}, status=403)
    try:
        data = json.loads(request.body.decode("utf-8"))
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON body."}, status=400)

    account_type = (data.get("type") or "shipper").lower()
    name = (data.get("name") or "").strip()
    phone = (data.get("phone") or "").strip()
    address = (data.get("address") or "").strip()
    if not name or not phone or not address:
        return JsonResponse({"error": "Name, phone, and address are required."}, status=400)

    model = Receiver if account_type == "receiver" else Shipper
    obj = model.objects.create(name=name, phone=phone, address=address)
    _log_audit(request, f"CREATE_{account_type.upper()}", obj.name, obj.phone)
    return JsonResponse(
        {
            "type": "receiver" if account_type == "receiver" else "shipper",
            "account": {
                "id": obj.id,
                "name": obj.name,
                "phone": obj.phone,
                "address": obj.address,
                "shipment_count": 0,
                "created_at": obj.created_at.strftime("%b %d, %Y"),
            },
        },
        status=201,
    )


@require_POST
def api_save_faq(request):
    if not _is_authorized_staff(request):
        return JsonResponse({"error": "Authentication required."}, status=403)
    try:
        data = json.loads(request.body.decode("utf-8"))
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON body."}, status=400)

    title = (data.get("title") or "").strip()
    description = (data.get("description") or "").strip()
    if not title or not description:
        return JsonResponse({"error": "Question title and answer are required."}, status=400)

    faq_id = data.get("id")
    if faq_id:
        faq = get_object_or_404(FAQ, pk=faq_id)
        faq.title = title
        faq.description = description
        faq.save()
    else:
        faq = FAQ.objects.create(title=title, description=description)

    _log_audit(request, "SAVE_FAQ", faq.title[:60], "Published to /faq")
    return JsonResponse(
        {
            "faq": {
                "id": faq.id,
                "title": faq.title,
                "description": faq.description,
                "updated_at": faq.updated_at.strftime("%b %d, %Y"),
            }
        }
    )


@require_POST
def api_delete_faq(request, pk):
    if not _is_authorized_staff(request):
        return JsonResponse({"error": "Authentication required."}, status=403)
    faq = get_object_or_404(FAQ, pk=pk)
    title = faq.title[:60]
    faq.delete()
    _log_audit(request, "DELETE_FAQ", title, "Removed from /faq")
    return JsonResponse({"deleted": pk})


@require_POST
def api_save_site_config(request):
    if not _is_authorized_staff(request):
        return JsonResponse({"error": "Authentication required."}, status=403)
    try:
        data = json.loads(request.body.decode("utf-8"))
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON body."}, status=400)

    cfg = SiteConfiguration.get_solo()

    text_fields = [
        "brand_name",
        "brand_tagline",
        "logo_url",
        "announcement_text",
        "hero_eyebrow",
        "hero_headline_line1",
        "hero_headline_line2",
        "hero_subtitle",
        "hero_cta_primary",
        "hero_cta_secondary",
        "contact_email",
        "contact_phone",
        "hub_address",
        "instagram_url",
        "default_currency",
        "currency_symbol",
        "mapbox_access_token",
        "mapbox_style",
    ]
    for field in text_fields:
        if field in data:
            setattr(cfg, field, str(data[field]).strip())

    if "announcement_enabled" in data:
        cfg.announcement_enabled = bool(data["announcement_enabled"])

    if "invoice_terms_days" in data and data["invoice_terms_days"] != "":
        try:
            cfg.invoice_terms_days = max(1, int(data["invoice_terms_days"]))
        except ValueError:
            return JsonResponse({"error": "Invalid invoice terms days."}, status=400)

    decimal_fields = [
        "rate_near_region",
        "rate_domestic",
        "rate_international",
        "pickup_fee",
        "per_kg_domestic",
        "per_kg_international",
        "fragile_fee",
        "express_domestic_fee",
        "express_intl_fee",
        "insurance_fee",
        "packaging_fee",
        "default_tax_rate",
        "default_fuel_surcharge_pct",
    ]
    for field in decimal_fields:
        if field in data and data[field] != "":
            try:
                setattr(cfg, field, Decimal(str(data[field])))
            except InvalidOperation:
                return JsonResponse({"error": f"Invalid numeric value for {field}."}, status=400)

    cfg.save()
    _log_audit(request, "PUBLISH_CMS", cfg.brand_name, "Updated storefront branding, pricing, and billing settings.")
    return JsonResponse({"site_config": _serialize_site_config(cfg)})


# =============================================================================
# CSV EXPORTS
# =============================================================================
@require_GET
def export_shipments_csv(request):
    if not _is_authorized_staff(request):
        return redirect(f"/dashboard/login/?next={request.path}")

    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="onthego_shipments_ledger.csv"'
    writer = csv.writer(response)
    writer.writerow(
        [
            "Tracking Number",
            "Carrier Reference",
            "Mode",
            "Status",
            "Shipper",
            "Receiver",
            "Origin",
            "Destination",
            "Weight (kg)",
            "Packages",
            "Payment Mode",
            "Total Freight",
            "Expected Delivery",
        ]
    )
    for s in Shipment.objects.select_related("shipper", "receiver").order_by("-created_at"):
        writer.writerow(
            [
                s.tracking_number,
                s.carrier_reference_no,
                s.shipment_mode,
                s.status,
                s.shipper.name,
                s.receiver.name,
                s.origin,
                s.destination,
                s.weight,
                s.package_count,
                s.payment_mode,
                s.total_freight,
                s.expected_delivery_date.strftime("%Y-%m-%d %H:%M") if s.expected_delivery_date else "",
            ]
        )
    return response


@require_GET
def export_finance_csv(request):
    if not _is_authorized_staff(request):
        return redirect(f"/dashboard/login/?next={request.path}")

    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="onthego_invoices_finance.csv"'
    writer = csv.writer(response)
    writer.writerow(
        [
            "Invoice Number",
            "Tracking Number",
            "Shipper",
            "Subtotal",
            "Fuel Surcharge",
            "Tax",
            "Total Amount",
            "Amount Paid",
            "Balance Due",
            "Status",
            "Payment Method",
            "Due Date",
        ]
    )
    for inv in Invoice.objects.select_related("shipment__shipper").order_by("-created_at"):
        writer.writerow(
            [
                inv.invoice_number,
                inv.shipment.tracking_number,
                inv.shipment.shipper.name,
                inv.subtotal,
                inv.fuel_surcharge,
                inv.tax_amount,
                inv.total_amount,
                inv.amount_paid,
                round(inv.balance_due, 2),
                inv.status,
                inv.payment_method,
                inv.due_date.strftime("%Y-%m-%d") if inv.due_date else "",
            ]
        )
    return response
