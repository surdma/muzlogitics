from datetime import date, timedelta
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from logistic.geo import haversine_km, interpolate_point, resolve_coordinates
from logistic.models import (
    AuditLog,
    DispatchMessage,
    Driver,
    DriverStatus,
    Expense,
    ExpenseCategory,
    Invoice,
    InvoiceStatus,
    KYCStatus,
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


class Command(BaseCommand):
    help = "Seed realistic African fleet logistics, Driver KYC, containers, nested packages, NGN invoices, and GPS breadcrumbs."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Replace existing demo shipments/invoices/expenses with fresh African NGN dataset.")

    def handle(self, *args, **options):
        User = get_user_model()
        if not User.objects.filter(is_staff=True).exists():
            User.objects.create_superuser("admin", "admin@onthego-logistics.com", "OnTheGo2026!")
            self.stdout.write(self.style.SUCCESS("Created default staff admin: admin / OnTheGo2026!"))

        # Ensure SiteConfiguration defaults to NGN (₦) with realistic Naira rates
        cfg = SiteConfiguration.get_solo()
        cfg.default_currency = "NGN"
        cfg.currency_symbol = "₦"
        if cfg.rate_near_region < 1000:
            cfg.rate_near_region = Decimal("12500.00")
            cfg.rate_domestic = Decimal("28500.00")
            cfg.rate_international = Decimal("145000.00")
            cfg.pickup_fee = Decimal("5500.00")
            cfg.per_kg_domestic = Decimal("1800.00")
            cfg.per_kg_international = Decimal("8500.00")
            cfg.fragile_fee = Decimal("9500.00")
            cfg.express_domestic_fee = Decimal("15000.00")
            cfg.express_intl_fee = Decimal("55000.00")
            cfg.insurance_fee = Decimal("12000.00")
            cfg.packaging_fee = Decimal("6500.00")
        cfg.save()

        if options.get("reset"):
            LocationPoint.objects.all().delete()
            Package.objects.all().delete()
            Invoice.objects.all().delete()
            Expense.objects.all().delete()
            Shipment.objects.all().delete()

        # Fleet Vehicles with Container & Seal Specs
        v1, _ = Vehicle.objects.update_or_create(
            unit_code="OTG-TRK-118",
            defaults=dict(
                mode=ShipmentMode.LAND,
                vehicle_type="15-Ton DAF Line-Haul Box Truck",
                registration_no="LAG-884-XY",
                container_number="OTGU-418902-4",
                seal_number="SEAL-LAG-99214",
                tare_weight_kg=3800.0,
                capacity_kg=15000.0,
                current_load_kg=11200.0,
                assigned_corridor="Apapa Port Yard → Abuja Wuse II Depot",
                last_checkpoint="Lokoja-Abuja Expressway Relay",
                fuel_level_pct=74,
                status=VehicleStatus.DISPATCHED,
                current_lat=7.8023,
                current_lng=6.7333,
                heading_deg=35,
                speed_kmh=76,
            ),
        )
        v2, _ = Vehicle.objects.update_or_create(
            unit_code="OTG-TRK-209",
            defaults=dict(
                mode=ShipmentMode.LAND,
                vehicle_type="10-Ton Iveco Insulated Cargo Van",
                registration_no="PHC-409-KG",
                container_number="OTGU-209114-8",
                seal_number="SEAL-IKJ-44108",
                tare_weight_kg=2900.0,
                capacity_kg=10000.0,
                current_load_kg=7450.0,
                assigned_corridor="Ikeja Industrial Hub → Port Harcourt Trans-Amadi",
                last_checkpoint="Benin Bypass Weighbridge",
                fuel_level_pct=62,
                status=VehicleStatus.DISPATCHED,
                current_lat=6.3350,
                current_lng=5.6037,
                heading_deg=118,
                speed_kmh=68,
            ),
        )
        v3, _ = Vehicle.objects.update_or_create(
            unit_code="OTG-AIR-402",
            defaults=dict(
                mode=ShipmentMode.AIR,
                vehicle_type="Boeing 737-800F Regional Freighter",
                registration_no="5N-OTG402",
                container_number="ULD-AKE-77412",
                seal_number="AIR-MMIA-8821",
                tare_weight_kg=1200.0,
                capacity_kg=22000.0,
                current_load_kg=18400.0,
                assigned_corridor="Lagos MMIA (LOS) → Accra Kotoka (ACC)",
                last_checkpoint="Export Tarmac Gate 4, Lagos",
                fuel_level_pct=94,
                status=VehicleStatus.DISPATCHED,
                current_lat=6.1200,
                current_lng=1.6500,
                heading_deg=265,
                speed_kmh=740,
            ),
        )
        v4, _ = Vehicle.objects.update_or_create(
            unit_code="OTG-SEA-09",
            defaults=dict(
                mode=ShipmentMode.SEA,
                vehicle_type="40ft High-Cube Ocean Container",
                registration_no="MSCU-449012-7",
                container_number="MSCU-449012-7",
                seal_number="PORT-TCIP-6610",
                tare_weight_kg=3900.0,
                capacity_kg=26500.0,
                current_load_kg=21400.0,
                assigned_corridor="Tin Can Island Port (LOS) → Tema Port (GH)",
                last_checkpoint="Apapa Anchorage Berth 6",
                fuel_level_pct=88,
                status=VehicleStatus.ACTIVE,
                current_lat=6.4335,
                current_lng=3.3422,
                heading_deg=250,
                speed_kmh=28,
            ),
        )
        v5, _ = Vehicle.objects.update_or_create(
            unit_code="OTG-VAN-204",
            defaults=dict(
                mode=ShipmentMode.LAND,
                vehicle_type="Mercedes Sprinter Metro Express",
                registration_no="LAG-204-OTG",
                container_number="METRO-BAY-204",
                seal_number="SEAL-VI-3109",
                tare_weight_kg=1400.0,
                capacity_kg=1800.0,
                current_load_kg=980.0,
                assigned_corridor="Ikeja Hub → Victoria Island / Lekki Phase 1",
                last_checkpoint="Ikeja Service Bay (Scheduled Brake Check)",
                fuel_level_pct=41,
                status=VehicleStatus.MAINTENANCE,
                current_lat=6.6018,
                current_lng=3.3515,
                heading_deg=0,
                speed_kmh=0,
            ),
        )

        # Drivers with Full KYC Identity Records
        d1, _ = Driver.objects.update_or_create(
            license_number="NGR-FRSC-88412",
            defaults=dict(
                full_name="Musa Ibrahim Danjuma",
                phone="+234 803 551 2041",
                email="musa.danjuma@onthego-logistics.com",
                national_id_type="NIN",
                national_id_number="4829-1104-7731",
                license_expiry=date(2028, 9, 15),
                kyc_status=KYCStatus.VERIFIED,
                guarantor_name="Alhaji Bello Danjuma",
                guarantor_phone="+234 802 119 4400",
                home_address="14 Sabo Commercial Road, Ikeja, Lagos",
                assigned_vehicle=v1,
                status=DriverStatus.IN_TRANSIT,
                completed_runs=184,
            ),
        )
        d2, _ = Driver.objects.update_or_create(
            license_number="NGR-FRSC-77319",
            defaults=dict(
                full_name="Chinedu Okafor",
                phone="+234 809 412 8803",
                email="chinedu.okafor@onthego-logistics.com",
                national_id_type="NIN",
                national_id_number="7712-9045-3318",
                license_expiry=date(2029, 3, 20),
                kyc_status=KYCStatus.VERIFIED,
                guarantor_name="Ngozi Okafor",
                guarantor_phone="+234 805 660 2291",
                home_address="22 Trans-Amadi Layout, Port Harcourt, Rivers",
                assigned_vehicle=v2,
                status=DriverStatus.IN_TRANSIT,
                completed_runs=241,
            ),
        )
        d3, _ = Driver.objects.update_or_create(
            license_number="NGR-AVN-55109",
            defaults=dict(
                full_name="Capt. Tunde Adeyemi",
                phone="+234 818 220 9914",
                email="tunde.adeyemi@onthego-logistics.com",
                national_id_type="PASSPORT",
                national_id_number="A11094822",
                license_expiry=date(2028, 12, 1),
                kyc_status=KYCStatus.VERIFIED,
                guarantor_name="On the Go Air Operations",
                guarantor_phone="+234 800 684 6683",
                home_address="MMIA Cargo Operations Wing, Ikeja, Lagos",
                assigned_vehicle=v3,
                status=DriverStatus.IN_TRANSIT,
                completed_runs=312,
            ),
        )
        d4, _ = Driver.objects.update_or_create(
            license_number="NGR-FRSC-61204",
            defaults=dict(
                full_name="Seyi Balogun",
                phone="+234 706 883 1140",
                email="seyi.balogun@onthego-logistics.com",
                national_id_type="NIN",
                national_id_number="6190-2214-8840",
                license_expiry=date(2027, 11, 30),
                kyc_status=KYCStatus.VERIFIED,
                guarantor_name="Kemi Balogun",
                guarantor_phone="+234 803 772 9012",
                home_address="8 Admiralty Road, Lekki Phase 1, Lagos",
                assigned_vehicle=v5,
                status=DriverStatus.ON_DUTY,
                completed_runs=129,
            ),
        )

        # African Commercial Shippers & Receivers
        sh1, _ = Shipper.objects.get_or_create(name="Dangote Agro & Solar Distribution", defaults=dict(phone="+234 802 990 1122", address="Warehouse 6, Apapa Wharf Road, Lagos"))
        sh2, _ = Shipper.objects.get_or_create(name="Kano MedTech Diagnostics Ltd", defaults=dict(phone="+234 805 441 7733", address="Plot 14, Ikeja Industrial Estate, Lagos"))
        sh3, _ = Shipper.objects.get_or_create(name="Zaria Textiles & Agro Exports", defaults=dict(phone="+234 809 331 5502", address="Bompai Industrial Area, Kano"))
        rc1, _ = Receiver.objects.get_or_create(name="Wuse II Energy Partners", defaults=dict(phone="+234 809 112 6644", address="Suite 4B, Adetokunbo Ademola Cres, Wuse II, Abuja"))
        rc2, _ = Receiver.objects.get_or_create(name="Trans-Amadi Industrial Supply", defaults=dict(phone="+234 803 771 4200", address="Plot 88, Trans-Amadi Industrial Layout, Port Harcourt"))
        rc3, _ = Receiver.objects.get_or_create(name="Accra West Medical Hub", defaults=dict(phone="+233 24 551 9012", address="Airport City Commercial Enclave, Accra, Ghana"))

        now = timezone.now()
        if Shipment.objects.count() == 0:
            seeds = [
                dict(
                    shipper=sh1, receiver=rc1, vehicle=v1, driver=d1,
                    origin="Apapa Port Yard, Lagos", destination="Wuse II Commercial Depot, Abuja",
                    o_lat=6.4488, o_lng=3.3590, d_lat=9.0765, d_lng=7.4796, c_lat=7.8023, c_lng=6.7333,
                    weight=640.0, product="Commercial 5kVA Solar Inverters & Lithium Packs",
                    total_freight=Decimal("485000.00"), package_count=8,
                    carrier="On the Go Line-Haul Fleet", mode=ShipmentMode.LAND,
                    status=ShipmentStatus.ENROUTE, pay=PaymentMode.ONLINE, progress=64,
                    container_no=v1.container_number, seal_no=v1.seal_number,
                    packages=[
                        ("Pallet", "5kVA Hybrid Solar Inverter Units (x4)", 4, 120, 80, 95, 360.0, Decimal("290000.00")),
                        ("Crate", "48V Lithium Battery Modules (Shock-Sealed)", 4, 90, 60, 50, 280.0, Decimal("195000.00")),
                    ],
                    points=[
                        (6.4488, 3.3590, 0, "Apapa Port Yard, Lagos — Intake & Seal Verified"),
                        (7.3775, 3.9470, 72, "Ibadan-Lagos Expressway Toll Gate"),
                        (7.8023, 6.7333, 76, "Lokoja Highway Relay Checkpoint"),
                    ],
                ),
                dict(
                    shipper=sh2, receiver=rc2, vehicle=v2, driver=d2,
                    origin="Ikeja Industrial Hub, Lagos", destination="Trans-Amadi Depot, Port Harcourt",
                    o_lat=6.6018, o_lng=3.3515, d_lat=4.8156, d_lng=7.0498, c_lat=6.3350, c_lng=5.6037,
                    weight=310.0, product="Cold-Chain Laboratory Reagents & Analyzers",
                    total_freight=Decimal("320000.00"), package_count=5,
                    carrier="On the Go Cold-Chain Fleet", mode=ShipmentMode.LAND,
                    status=ShipmentStatus.ENROUTE, pay=PaymentMode.ONLINE, progress=58,
                    container_no=v2.container_number, seal_no=v2.seal_number,
                    packages=[
                        ("Insulated Box", "PCR Diagnostic Reagent Packs (2–8°C)", 3, 60, 45, 45, 130.0, Decimal("180000.00")),
                        ("Flight Case", "Automated Hematology Analyzer", 2, 85, 65, 70, 180.0, Decimal("140000.00")),
                    ],
                    points=[
                        (6.6018, 3.3515, 0, "Ikeja Industrial Hub — Temperature Logged 4.2°C"),
                        (6.3350, 5.6037, 68, "Benin Bypass Weighbridge Check"),
                    ],
                ),
                dict(
                    shipper=sh2, receiver=rc3, vehicle=v3, driver=d3,
                    origin="MMIA Cargo Terminal, Lagos (LOS)", destination="Kotoka Cargo Village, Accra (ACC)",
                    o_lat=6.5774, o_lng=3.3212, d_lat=5.6037, d_lng=-0.1870, c_lat=6.1200, c_lng=1.6500,
                    weight=88.5, product="Priority Surgical Monitoring Kits",
                    total_freight=Decimal("640000.00"), package_count=3,
                    carrier="On the Go Regional Air Cargo", mode=ShipmentMode.AIR,
                    status=ShipmentStatus.ENROUTE, pay=PaymentMode.ONLINE, progress=52,
                    container_no=v3.container_number, seal_no=v3.seal_number,
                    packages=[
                        ("Air Crate", "Multi-Parameter ICU Patient Monitors", 3, 70, 55, 50, 88.5, Decimal("640000.00")),
                    ],
                    points=[
                        (6.5774, 3.3212, 0, "MMIA Export Customs Cleared, Lagos"),
                        (6.1200, 1.6500, 740, "In-Flight Gulf of Guinea Corridor (LOS → ACC)"),
                    ],
                ),
                dict(
                    shipper=sh3, receiver=rc1, vehicle=v1, driver=d1,
                    origin="Bompai Industrial Area, Kano", destination="Wuse II Commercial Depot, Abuja",
                    o_lat=12.0022, o_lng=8.5920, d_lat=9.0765, d_lng=7.4796, c_lat=9.0765, c_lng=7.4796,
                    weight=920.0, product="Commercial Cotton Bales & Packaging Stock",
                    total_freight=Decimal("275000.00"), package_count=12,
                    carrier="On the Go Line-Haul Fleet", mode=ShipmentMode.LAND,
                    status=ShipmentStatus.DELIVERED, pay=PaymentMode.CASH, progress=100,
                    container_no="OTGU-418902-4", seal_no="SEAL-KAN-1102",
                    packages=[
                        ("Bale", "Export-Grade Woven Cotton Bales", 12, 110, 75, 70, 920.0, Decimal("275000.00")),
                    ],
                    points=[
                        (12.0022, 8.5920, 0, "Bompai Yard, Kano — Dispatched"),
                        (9.0765, 7.4796, 0, "Wuse II Depot, Abuja — Signed POD Locked"),
                    ],
                ),
                dict(
                    shipper=sh1, receiver=rc3, vehicle=v4, driver=d4,
                    origin="Tin Can Island Port, Lagos", destination="Tema Port Terminal, Accra",
                    o_lat=6.4335, o_lng=3.3422, d_lat=5.6698, d_lng=-0.0166, c_lat=6.4335, c_lng=3.3422,
                    weight=4200.0, product="Industrial Milling Spares & Steel Framing (LCL)",
                    total_freight=Decimal("1250000.00"), package_count=16,
                    carrier="On the Go West Africa Ocean", mode=ShipmentMode.SEA,
                    status=ShipmentStatus.PENDING, pay=PaymentMode.ONLINE, progress=18,
                    container_no=v4.container_number, seal_no=v4.seal_number,
                    packages=[
                        ("Steel Crate", "CNC Industrial Milling Rollers", 10, 140, 100, 90, 2800.0, Decimal("850000.00")),
                        ("Pallet", "Galvanized Support Framing", 6, 150, 110, 80, 1400.0, Decimal("400000.00")),
                    ],
                    points=[
                        (6.4335, 3.3422, 0, "Tin Can Island Berth 6 — Container Sealed & Staged"),
                    ],
                ),
            ]

            for idx, item in enumerate(seeds):
                dist = haversine_km(item["o_lat"], item["o_lng"], item["d_lat"], item["d_lng"])
                sh = Shipment.objects.create(
                    shipper=item["shipper"],
                    receiver=item["receiver"],
                    assigned_vehicle=item["vehicle"],
                    assigned_driver=item["driver"],
                    container_no=item["container_no"],
                    seal_no=item["seal_no"],
                    origin=item["origin"],
                    destination=item["destination"],
                    origin_lat=item["o_lat"],
                    origin_lng=item["o_lng"],
                    destination_lat=item["d_lat"],
                    destination_lng=item["d_lng"],
                    current_lat=item["c_lat"],
                    current_lng=item["c_lng"],
                    distance_km=dist,
                    progress_pct=item["progress"],
                    weight=item["weight"],
                    product=item["product"],
                    total_freight=item["total_freight"],
                    package_count=item["package_count"],
                    carrier=item["carrier"],
                    shipment_mode=item["mode"],
                    quantity=item["package_count"],
                    status=item["status"],
                    payment_mode=item["pay"],
                    pick_up_on=now - timedelta(days=idx + 1),
                    departure_on=now - timedelta(hours=10 + idx * 4),
                    expected_delivery_date=now + timedelta(days=2 + idx),
                    comments=f"Container {item['container_no']} · Seal {item['seal_no']} verified at hub intake.",
                )

                for p_type, p_desc, qty, l, w, h, wt, pr in item["packages"]:
                    Package.objects.create(
                        shipment=sh, piece_type=p_type, description=p_desc,
                        quantity=qty, length=l, width=w, height=h, weight=wt, price=pr,
                    )

                for lat, lng, spd, lbl in item["points"]:
                    LocationPoint.objects.create(
                        shipment=sh, vehicle=item["vehicle"], latitude=lat, longitude=lng,
                        speed_kmh=spd, heading_deg=item["vehicle"].heading_deg,
                        location_label=lbl, recorded_by=item["driver"].full_name,
                    )
                    ShipmentHistory.objects.create(
                        shipment=sh, location=lbl, status=item["status"],
                        updated_by=item["driver"].full_name, remarks=lbl,
                        latitude=lat, longitude=lng,
                    )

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
            Expense.objects.create(category=ExpenseCategory.FUEL, vendor="TotalEnergies Apapa Commercial Depot", amount=Decimal("142500.00"), vehicle=v1, notes="Diesel bulk refill for Lagos–Abuja corridor")
            Expense.objects.create(category=ExpenseCategory.CUSTOMS, vendor="MMIA Export Clearance Desk", amount=Decimal("95000.00"), vehicle=v3, notes="ECOWAS regional airway clearance fee")
            Expense.objects.create(category=ExpenseCategory.MAINTENANCE, vendor="Ikeja Heavy Fleet Workshop", amount=Decimal("68000.00"), vehicle=v5, notes="Brake pad service and wheel alignment")
            Expense.objects.create(category=ExpenseCategory.PORT_FEE, vendor="Tin Can Island Terminal Handling", amount=Decimal("185000.00"), vehicle=v4, notes="40ft container berth staging & seal inspection")

        if DispatchMessage.objects.count() == 0:
            DispatchMessage.objects.create(channel="general", sender_name="admin", sender_role="Superuser", body="Morning Lagos–Abuja & Port Harcourt corridors active. All drivers passed FRSC & NIN KYC verification.")
            DispatchMessage.objects.create(channel="customs", sender_name="admin", sender_role="Superuser", priority="URGENT", body="ECOWAS airway manifest for LOS → ACC cleared MMIA export gate.")

        if AuditLog.objects.count() == 0:
            AuditLog.objects.create(actor="system", action="SEED_AFRICA_OPS", target="On the Go", details="Initialized NGN currency, verified Driver KYC, containers, packages, and GPS breadcrumbs.")

        self.stdout.write(self.style.SUCCESS("On the Go Africa enterprise seed complete (NGN ₦)."))
