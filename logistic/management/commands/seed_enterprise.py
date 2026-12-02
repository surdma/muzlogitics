from datetime import timedelta
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from logistic.models import (
    AuditLog,
    DispatchMessage,
    Driver,
    DriverStatus,
    Expense,
    ExpenseCategory,
    Invoice,
    InvoiceStatus,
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


class Command(BaseCommand):
    help = "Seed realistic enterprise fleet, finance, shipment, and dispatch chat data for On the Go."

    def handle(self, *args, **options):
        User = get_user_model()
        if not User.objects.filter(is_staff=True).exists():
            User.objects.create_superuser("admin", "admin@onthego-logistics.com", "OnTheGo2026!")
            self.stdout.write(self.style.SUCCESS("Created default staff admin: admin / OnTheGo2026!"))

        cfg = SiteConfiguration.get_solo()

        # Fleet Vehicles
        v1, _ = Vehicle.objects.get_or_create(
            unit_code="OTG-AIR-402",
            defaults=dict(
                mode=ShipmentMode.AIR,
                vehicle_type="Widebody Cargo Charter",
                registration_no="5N-OTG402",
                capacity_kg=12000,
                current_load_kg=9800,
                assigned_corridor="Lagos (LOS) → London (LHR)",
                last_checkpoint="MMIA Export Cargo Terminal",
                fuel_level_pct=92,
                status=VehicleStatus.DISPATCHED,
            ),
        )
        v2, _ = Vehicle.objects.get_or_create(
            unit_code="OTG-TRK-118",
            defaults=dict(
                mode=ShipmentMode.LAND,
                vehicle_type="12-Ton Line-Haul Box Truck",
                registration_no="LAG-884-OTG",
                capacity_kg=12000,
                current_load_kg=8400,
                assigned_corridor="Apapa Yard → Abuja Central Depot",
                last_checkpoint="Lokoja Highway Relay",
                fuel_level_pct=74,
                status=VehicleStatus.DISPATCHED,
            ),
        )
        v3, _ = Vehicle.objects.get_or_create(
            unit_code="OTG-SEA-09",
            defaults=dict(
                mode=ShipmentMode.SEA,
                vehicle_type="40ft Consolidated Container",
                registration_no="MSCU-449012",
                capacity_kg=26000,
                current_load_kg=19760,
                assigned_corridor="Rotterdam (RTM) → Tin Can Port (LOS)",
                last_checkpoint="Rotterdam Terminal 4 Seal Check",
                fuel_level_pct=100,
                status=VehicleStatus.ACTIVE,
            ),
        )
        v4, _ = Vehicle.objects.get_or_create(
            unit_code="OTG-VAN-204",
            defaults=dict(
                mode=ShipmentMode.LAND,
                vehicle_type="Express Metro Sprinter Van",
                registration_no="LAG-204-OTG",
                capacity_kg=1800,
                current_load_kg=1120,
                assigned_corridor="Ikeja Hub → Victoria Island / Lekki Loop",
                last_checkpoint="Admiralty Way Drop #14",
                fuel_level_pct=61,
                status=VehicleStatus.ACTIVE,
            ),
        )

        # Drivers
        Driver.objects.get_or_create(
            license_number="NGR-DRV-88412",
            defaults=dict(full_name="Musa Ibrahim", phone="+234 803 551 2041", assigned_vehicle=v2, status=DriverStatus.IN_TRANSIT, completed_runs=142),
        )
        Driver.objects.get_or_create(
            license_number="NGR-DRV-77319",
            defaults=dict(full_name="Chinedu Okafor", phone="+234 809 412 8803", assigned_vehicle=v4, status=DriverStatus.ON_DUTY, completed_runs=218),
        )

        # Shippers & Receivers
        sh1, _ = Shipper.objects.get_or_create(name="Kano Instruments Ltd", defaults=dict(phone="+234 802 990 1122", address="Plot 14, Victoria Island, Lagos"))
        sh2, _ = Shipper.objects.get_or_create(name="Helios Grid Supply", defaults=dict(phone="+234 805 441 7733", address="Warehouse 6, Apapa Industrial Yard, Lagos"))
        rc1, _ = Receiver.objects.get_or_create(name="Thames Diagnostics UK", defaults=dict(phone="+44 20 7946 0821", address="18 Docklands Way, London E14"))
        rc2, _ = Receiver.objects.get_or_create(name="Wuse Energy Partners", defaults=dict(phone="+234 809 112 6644", address="Suite 4B, Wuse II Commercial District, Abuja"))

        now = timezone.now()
        if Shipment.objects.count() == 0:
            s1 = Shipment.objects.create(
                shipper=sh1, receiver=rc1, origin="Lagos Hub (LOS)", destination="London Gateway (LHR)",
                weight=18.4, product="Precision Optical Sensors (Fragile)", total_freight=Decimal("420.00"),
                package_count=2, carrier="On the Go Air Cargo", shipment_mode=ShipmentMode.AIR,
                status=ShipmentStatus.ENROUTE, payment_mode=PaymentMode.ONLINE,
                pick_up_on=now - timedelta(days=1), departure_on=now - timedelta(hours=6),
                expected_delivery_date=now + timedelta(days=2), comments="Shock-indicator seals verified.",
            )
            ShipmentHistory.objects.create(shipment=s1, location="MMIA Cargo Terminal, LOS", status=ShipmentStatus.ENROUTE, updated_by="admin", remarks="Export customs cleared; loaded onto OTG-AIR-402.")

            s2 = Shipment.objects.create(
                shipper=sh2, receiver=rc2, origin="Apapa Distribution Yard", destination="Abuja Central Depot",
                weight=145.0, product="Commercial Solar Inverters", total_freight=Decimal("265.00"),
                package_count=6, carrier="On the Go Line-Haul Fleet", shipment_mode=ShipmentMode.LAND,
                status=ShipmentStatus.DELIVERED, payment_mode=PaymentMode.ONLINE,
                pick_up_on=now - timedelta(days=4), departure_on=now - timedelta(days=3),
                expected_delivery_date=now - timedelta(days=1), comments="Signed POD locked.",
            )
            ShipmentHistory.objects.create(shipment=s2, location="Wuse II Commercial Depot, Abuja", status=ShipmentStatus.DELIVERED, updated_by="Musa Ibrahim", remarks="Signed intact by receiving manager. Record locked.")

            s3 = Shipment.objects.create(
                shipper=sh1, receiver=rc2, origin="Port of Rotterdam (RTM)", destination="Tin Can Island Port (LOS)",
                weight=1480.0, product="Industrial Packaging Rollers (LCL)", total_freight=Decimal("1890.00"),
                package_count=14, carrier="On the Go Ocean Freight", shipment_mode=ShipmentMode.SEA,
                status=ShipmentStatus.PENDING, payment_mode=PaymentMode.CASH,
                pick_up_on=now, departure_on=now + timedelta(days=1),
                expected_delivery_date=now + timedelta(days=14), comments="Container seal #RTM-88412 staged.",
            )
            ShipmentHistory.objects.create(shipment=s3, location="Port of Rotterdam Terminal 4", status=ShipmentStatus.PENDING, updated_by="admin", remarks="Consolidated LCL container sealed for vessel departure.")

            for sh in (s1, s2, s3):
                subtotal = sh.total_freight
                fuel = (subtotal * cfg.default_fuel_surcharge_pct / Decimal("100")).quantize(Decimal("0.01"))
                tax = ((subtotal + fuel) * cfg.default_tax_rate / Decimal("100")).quantize(Decimal("0.01"))
                total = subtotal + fuel + tax
                paid = sh.status == ShipmentStatus.DELIVERED
                Invoice.objects.create(
                    shipment=sh, subtotal=subtotal, fuel_surcharge=fuel, tax_amount=tax,
                    total_amount=total, amount_paid=total if paid else Decimal("0.00"),
                    status=InvoiceStatus.PAID if paid else InvoiceStatus.UNPAID,
                    due_date=(now + timedelta(days=cfg.invoice_terms_days)).date(),
                    paid_at=now if paid else None, payment_method=sh.payment_mode,
                )

        if Expense.objects.count() == 0:
            Expense.objects.create(category=ExpenseCategory.FUEL, vendor="TotalEnergies Apapa Depot", amount=Decimal("145.00"), vehicle=v2, notes="Diesel refill for Lagos-Abuja run")
            Expense.objects.create(category=ExpenseCategory.CUSTOMS, vendor="MMIA Export Clearance Desk", amount=Decimal("82.50"), vehicle=v1, notes="Priority airway clearance fee")
            Expense.objects.create(category=ExpenseCategory.MAINTENANCE, vendor="Ikeja Fleet Workshop", amount=Decimal("64.00"), vehicle=v4, notes="Brake pad service and alignment")

        if DispatchMessage.objects.count() == 0:
            DispatchMessage.objects.create(channel="general", sender_name="admin", sender_role="Superuser", body="Morning briefing: all 4 primary fleet units cleared pre-trip inspection. Metro cutoff remains 16:00 WAT.")
            DispatchMessage.objects.create(channel="customs", sender_name="admin", sender_role="Superuser", priority="URGENT", body="Airway bill for LOS→LHR cleared export gate ahead of schedule.")

        if AuditLog.objects.count() == 0:
            AuditLog.objects.create(actor="system", action="SEED_ENTERPRISE", target="On the Go", details="Initialized enterprise fleet, finance, and dispatch modules.")

        # Backfill accurate geospatial coordinates on seeded vehicles & shipments
        from logistic.geo import haversine_km, interpolate_point, resolve_coordinates

        vehicle_coords = {
            "OTG-AIR-402": (32.8, 1.2, 345, 780),
            "OTG-TRK-118": (7.8023, 6.7333, 35, 74),
            "OTG-SEA-09": (36.1, -6.2, 195, 34),
            "OTG-VAN-204": (6.4474, 3.4723, 110, 48),
        }
        for code, (lat, lng, heading, speed) in vehicle_coords.items():
            Vehicle.objects.filter(unit_code=code).update(
                current_lat=lat, current_lng=lng, heading_deg=heading, speed_kmh=speed
            )

        for sh in Shipment.objects.all():
            o_lat, o_lng = resolve_coordinates(sh.origin, (6.5244, 3.3792))
            d_lat, d_lng = resolve_coordinates(sh.destination, (9.0765, 7.3986))
            dist = haversine_km(o_lat, o_lng, d_lat, d_lng)
            prog = 100 if sh.status == ShipmentStatus.DELIVERED else (68 if sh.status == ShipmentStatus.ENROUTE else 32)
            c_lat, c_lng = interpolate_point(o_lat, o_lng, d_lat, d_lng, prog / 100.0)
            Shipment.objects.filter(pk=sh.pk).update(
                origin_lat=o_lat,
                origin_lng=o_lng,
                destination_lat=d_lat,
                destination_lng=d_lng,
                current_lat=c_lat,
                current_lng=c_lng,
                distance_km=dist,
                progress_pct=prog,
            )

        self.stdout.write(self.style.SUCCESS("On the Go enterprise seed complete."))
