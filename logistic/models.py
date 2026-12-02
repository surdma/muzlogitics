import uuid
from django.db import models
from django.utils import timezone
from djmoney.models.fields import MoneyField

# Base model for common fields
class BaseModel(models.Model):
    created_at = models.DateTimeField(
        auto_now_add=True, help_text="The date and time when the record was created."
    )
    updated_at = models.DateTimeField(
        auto_now=True, help_text="The date and time when the record was last updated."
    )

    class Meta:
        abstract = True


# Choices using models.TextChoices
class ShipmentMode(models.TextChoices):
    AIR = "AIR", "Air Freight"
    SEA = "SEA", "Sea Freight"
    LAND = "LAND", "Land Freight"


class PaymentMode(models.TextChoices):
    CASH = "CASH", "Cash"
    ONLINE = "ONLINE", "Online"


class ShipmentStatus(models.TextChoices):
    ENROUTE = "ENROUTE", "Enroute"
    DELIVERED = "DELIVERED", "Delivered"
    PENDING = "PENDING", "Pending"


class Shipper(BaseModel):
    name = models.CharField(
        max_length=255, help_text="Full name of the shipper sending the package."
    )
    address = models.TextField(
        help_text="Complete address of the shipper, including street, city, state, and country."
    )
    phone = models.CharField(
        max_length=20,
        help_text="Contact phone number of the shipper, including country code (e.g., +8801676270892).",
    )

    def __str__(self):
        return self.name


class Receiver(BaseModel):
    name = models.CharField(
        max_length=255, help_text="Full name of the receiver receiving the package."
    )
    address = models.TextField(
        help_text="Complete address of the receiver, including street, city, state, and country."
    )
    phone = models.CharField(
        max_length=20,
        help_text="Contact phone number of the receiver, including country code (e.g., +880255662000).",
    )

    def __str__(self):
        return self.name


class Shipment(BaseModel):
    shipper = models.ForeignKey(
        Shipper,
        on_delete=models.CASCADE,
        help_text="The shipper responsible for sending the shipment.",
    )
    receiver = models.ForeignKey(
        Receiver,
        on_delete=models.CASCADE,
        help_text="The receiver designated to receive the shipment.",
    )
    tracking_number = models.CharField(
        max_length=50,
        unique=True,
        editable=False,
        help_text="Unique tracking number auto-generated for the shipment (e.g., INTL250311XXXXILG).",
    )
    origin = models.CharField(
        max_length=100,
        help_text="Country or location where the shipment originates (e.g., United States).",
    )
    destination = models.CharField(
        max_length=100,
        help_text="Country or location where the shipment is headed (e.g., Bangladesh).",
    )
    weight = models.FloatField(
        help_text="Total weight of the shipment in kilograms (e.g., 0.5 kg)."
    )
    product = models.CharField(
        max_length=100,
        help_text="Description of the item being shipped (e.g., DOCUMENTS).",
    )
    total_freight = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text="Total freight cost for the shipment in dollars (e.g., 85.00).",
    )
    package_count = models.IntegerField(
        default=1, help_text="Number of packages in the shipment (e.g., 1)."
    )
    carrier = models.CharField(
        max_length=100,
        help_text="Name of the carrier handling the shipment (e.g., International Logistic).",
    )
    shipment_mode = models.CharField(
        max_length=10,
        choices=ShipmentMode.choices,
        help_text="Mode of transportation for the shipment (e.g., Air Freight).",
    )
    quantity = models.IntegerField(
        default=1, help_text="Quantity of items within the package (e.g., 1)."
    )
    status = models.CharField(
        max_length=20,
        choices=ShipmentStatus.choices,
        default=ShipmentStatus.PENDING,
        help_text="Current status of the shipment (e.g., Delivered).",
    )
    carrier_reference_no = models.CharField(
        max_length=50,
        unique=True,
        editable=False,
        help_text="Carrier-specific reference number for the shipment (e.g., MUZ0202050954848ILG).",
    )
    payment_mode = models.CharField(
        max_length=20,
        choices=PaymentMode.choices,
        help_text="Method of payment for the shipment (e.g., CASH).",
    )
    expected_delivery_date = models.DateTimeField(
        help_text="Date and time when the shipment is expected to be delivered (e.g., February 3, 2025 00:00)."
    )
    departure_on = models.DateTimeField(
        help_text="Date and time when the shipment departs (e.g., January 30, 2025 00:00)."
    )
    pick_up_on = models.DateTimeField(
        help_text="Date when the shipment was picked up (e.g., January 30, 2025)."
    )
    comments = models.TextField(
        blank=True,
        null=True,
        help_text="Additional notes or comments about the shipment (optional).",
    )

    # Geospatial Telemetry Coordinates
    origin_lat = models.FloatField(default=6.5244)
    origin_lng = models.FloatField(default=3.3792)
    destination_lat = models.FloatField(default=9.0765)
    destination_lng = models.FloatField(default=7.3986)
    current_lat = models.FloatField(default=6.5244)
    current_lng = models.FloatField(default=3.3792)
    distance_km = models.FloatField(default=0.0)
    progress_pct = models.PositiveSmallIntegerField(default=15)

    # Assigned Fleet Asset, Driver & Container Metadata
    assigned_vehicle = models.ForeignKey(
        "Vehicle", on_delete=models.SET_NULL, null=True, blank=True, related_name="shipments"
    )
    assigned_driver = models.ForeignKey(
        "Driver", on_delete=models.SET_NULL, null=True, blank=True, related_name="shipments"
    )
    container_no = models.CharField(max_length=50, blank=True, default="")
    seal_no = models.CharField(max_length=50, blank=True, default="")

    def save(self, *args, **kwargs):
        if not self.tracking_number:  # Generate only if not already set
            current_date = timezone.now().strftime(
                "%y%m%d"
            ) 
            unique_id = str(
                uuid.uuid4().hex[:6].upper()
            )
            if self.shipment_mode == ShipmentMode.AIR:
                prefix = "AIR"
            elif self.shipment_mode == ShipmentMode.LAND:
                prefix = "LAN"
            elif self.shipment_mode == ShipmentMode.SEA:
                prefix = "SEA"
            else:
                prefix = "MUZL"
            self.tracking_number = f"{prefix}{current_date}{unique_id}ILG"
            
        if not self.carrier_reference_no:  # Generate only if not already set
            current_date = timezone.now().strftime(
                "%y%m%d"
            ) 
            unique_id = str(
                uuid.uuid4().hex[:6].upper()
            )
            self.carrier_reference_no = f"MUZ{current_date}REF{unique_id}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Shipment {self.tracking_number} - {self.status}"


class Package(BaseModel):
    shipment = models.ForeignKey(
        Shipment,
        on_delete=models.CASCADE,
        related_name="packages",
        help_text="The shipment this package belongs to.",
    )
    quantity = models.IntegerField(
        default=1, help_text="Number of items in this package (e.g., 1)."
    )
    piece_type = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        help_text="Type of package piece (optional, e.g., box, envelope).",
    )
    description = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        help_text="Description of the package contents (optional).",
    )
    length = models.FloatField(
        default=0.0, help_text="Length of the package in centimeters (e.g., 0.0)."
    )
    width = models.FloatField(
        default=0.0, help_text="Width of the package in centimeters (e.g., 0.0)."
    )
    height = models.FloatField(
        default=0.0, help_text="Height of the package in centimeters (e.g., 0.0)."
    )
    weight = models.FloatField(
        default=0.0, help_text="Weight of the package in kilograms (e.g., 0.0)."
    )
    
    price = MoneyField(max_digits=14, decimal_places=2, default_currency="NGN", default=0)

    def __str__(self):
        return f"Package for Shipment {self.shipment.tracking_number}"


class ShipmentHistory(BaseModel):
    shipment = models.ForeignKey(
        Shipment,
        on_delete=models.CASCADE,
        related_name="history",
        help_text="The shipment this history entry relates to.",
    )
    timestamp = models.DateTimeField(
        auto_now=True,
        help_text="Date and tie of the shipment status update (e.g., 2025-02-03:08:13 am).",
    )
    location = models.CharField(
        max_length=100,
        help_text="Location where the status update occurred (e.g., BANGLADESH).",
    )
    status = models.CharField(
        max_length=20,
        choices=ShipmentStatus.choices,
        help_text="Status of the shipment at this point (e.g., Delivered).",
    )
    updated_by = models.CharField(
        max_length=100,
        help_text="Entity or person who updated the status (e.g., International Logistics).",
    )
    remarks = models.TextField(
        blank=True,
        null=True,
        help_text="Additional remarks about the status update (optional).",
    )
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)

    def __str__(self):
        return f"History {self.status} at {self.location} for {self.shipment.tracking_number}"


class FAQ(BaseModel):
    title = models.CharField(max_length=250)
    description = models.TextField()

    def __str__(self):
        return self.title


class SiteConfiguration(BaseModel):
    """Singleton configuration powering consumer storefront copy, branding, and rate calculator fees."""

    # Brand & Identity
    brand_name = models.CharField(max_length=80, default="On the Go")
    brand_tagline = models.CharField(max_length=80, default="Fleet & Freight")
    logo_url = models.CharField(
        max_length=500,
        blank=True,
        default="",
        help_text="Optional custom logo image URL. Leave blank to use the built-in On the Go SVG mark.",
    )
    announcement_enabled = models.BooleanField(default=False)
    announcement_text = models.CharField(
        max_length=220,
        blank=True,
        default="Same-day metro dispatch cutoff is 16:00 WAT. Live air and sea tracking active 24/7.",
    )

    # Consumer Hero Copy
    hero_eyebrow = models.CharField(
        max_length=120, default="On the Go · Air, Sea & Land Dispatch"
    )
    hero_headline_line1 = models.CharField(
        max_length=120, default="Move cargo on schedule."
    )
    hero_headline_line2 = models.CharField(
        max_length=120, default="Track every handover."
    )
    hero_subtitle = models.TextField(
        default="On the Go coordinates commercial freight and daily fleet deliveries with auto-generated tracking codes, milestone scans, and upfront rate estimates."
    )
    hero_cta_primary = models.CharField(max_length=60, default="Track a Shipment")
    hero_cta_secondary = models.CharField(
        max_length=60, default="Estimate Delivery Cost"
    )

    # Contact & Socials
    contact_email = models.EmailField(default="dispatch@onthego-logistics.com")
    contact_phone = models.CharField(max_length=40, default="+234 (0) 800-OTG-MOVE")
    hub_address = models.CharField(
        max_length=200,
        default="On the Go Cargo Terminal, Ikeja Industrial Estate",
    )
    instagram_url = models.URLField(default="https://www.instagram.com/")

    # Dynamic Rate Calculator Pricing (Africa-first NGN defaults)
    default_currency = models.CharField(
        max_length=8,
        default="NGN",
        choices=[
            ("NGN", "Nigerian Naira (₦)"),
            ("GHS", "Ghanaian Cedi (₵)"),
            ("KES", "Kenyan Shilling (KSh)"),
            ("ZAR", "South African Rand (R)"),
            ("XOF", "West African CFA (CFA)"),
            ("USD", "US Dollar ($)"),
            ("GBP", "British Pound (£)"),
            ("EUR", "Euro (€)"),
        ],
    )
    currency_symbol = models.CharField(max_length=8, default="₦")
    rate_near_region = models.DecimalField(max_digits=12, decimal_places=2, default=12500.00)
    rate_domestic = models.DecimalField(max_digits=12, decimal_places=2, default=28500.00)
    rate_international = models.DecimalField(
        max_digits=12, decimal_places=2, default=145000.00
    )
    pickup_fee = models.DecimalField(max_digits=12, decimal_places=2, default=5500.00)
    per_kg_domestic = models.DecimalField(max_digits=12, decimal_places=2, default=1800.00)
    per_kg_international = models.DecimalField(
        max_digits=12, decimal_places=2, default=8500.00
    )
    fragile_fee = models.DecimalField(max_digits=12, decimal_places=2, default=9500.00)
    express_domestic_fee = models.DecimalField(
        max_digits=12, decimal_places=2, default=15000.00
    )
    express_intl_fee = models.DecimalField(
        max_digits=12, decimal_places=2, default=55000.00
    )
    insurance_fee = models.DecimalField(max_digits=12, decimal_places=2, default=12000.00)
    packaging_fee = models.DecimalField(max_digits=12, decimal_places=2, default=6500.00)

    # Enterprise Billing & Invoice Defaults
    default_tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=7.50)
    default_fuel_surcharge_pct = models.DecimalField(max_digits=5, decimal_places=2, default=5.00)
    invoice_terms_days = models.PositiveIntegerField(default=15)

    # Mapbox & Geospatial Configuration
    mapbox_access_token = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text="Optional Mapbox public token (pk.ey...). Overrides MAPBOX_ACCESS_TOKEN env var.",
    )
    mapbox_style = models.CharField(
        max_length=80,
        default="mapbox://styles/mapbox/dark-v11",
    )

    class Meta:
        verbose_name = "Site Configuration"
        verbose_name_plural = "Site Configuration"

    @classmethod
    def get_solo(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def save(self, *args, **kwargs):
        symbol_map = {
            "NGN": "₦",
            "GHS": "₵",
            "KES": "KSh ",
            "ZAR": "R",
            "XOF": "CFA ",
            "USD": "$",
            "GBP": "£",
            "EUR": "€",
        }
        self.currency_symbol = symbol_map.get(self.default_currency, "₦")
        super().save(*args, **kwargs)

    def to_pricing_dict(self):
        return {
            "currency_code": self.default_currency,
            "currency": self.currency_symbol,
            "near_region": float(self.rate_near_region),
            "domestic": float(self.rate_domestic),
            "international": float(self.rate_international),
            "pickup_fee": float(self.pickup_fee),
            "per_kg_domestic": float(self.per_kg_domestic),
            "per_kg_international": float(self.per_kg_international),
            "fragile_fee": float(self.fragile_fee),
            "express_domestic_fee": float(self.express_domestic_fee),
            "express_intl_fee": float(self.express_intl_fee),
            "insurance_fee": float(self.insurance_fee),
            "packaging_fee": float(self.packaging_fee),
        }

    def __str__(self):
        return f"{self.brand_name} Storefront Settings"


class VehicleStatus(models.TextChoices):
    ACTIVE = "ACTIVE", "Active"
    DISPATCHED = "DISPATCHED", "Dispatched"
    MAINTENANCE = "MAINTENANCE", "In Maintenance"
    IDLE = "IDLE", "Idle at Hub"


class Vehicle(BaseModel):
    unit_code = models.CharField(max_length=32, unique=True)
    mode = models.CharField(max_length=10, choices=ShipmentMode.choices, default=ShipmentMode.LAND)
    vehicle_type = models.CharField(max_length=100)
    registration_no = models.CharField(max_length=40, blank=True, default="")
    capacity_kg = models.FloatField(default=5000.0)
    current_load_kg = models.FloatField(default=0.0)
    assigned_corridor = models.CharField(max_length=160, default="Regional Hub Loop")
    last_checkpoint = models.CharField(max_length=160, blank=True, default="Primary Sorting Hub")
    fuel_level_pct = models.PositiveSmallIntegerField(default=85)
    status = models.CharField(max_length=20, choices=VehicleStatus.choices, default=VehicleStatus.ACTIVE)
    current_lat = models.FloatField(default=6.5244)
    current_lng = models.FloatField(default=3.3792)
    heading_deg = models.PositiveSmallIntegerField(default=45)
    speed_kmh = models.PositiveSmallIntegerField(default=68)
    container_number = models.CharField(max_length=50, blank=True, default="")
    seal_number = models.CharField(max_length=50, blank=True, default="")
    tare_weight_kg = models.FloatField(default=2200.0)

    @property
    def utilization_pct(self):
        if self.capacity_kg <= 0:
            return 0
        return min(100, round((self.current_load_kg / self.capacity_kg) * 100))

    def __str__(self):
        return f"{self.unit_code} ({self.mode})"


class DriverStatus(models.TextChoices):
    ON_DUTY = "ON_DUTY", "On Duty"
    IN_TRANSIT = "IN_TRANSIT", "In Transit"
    OFF_DUTY = "OFF_DUTY", "Off Duty"


class KYCStatus(models.TextChoices):
    VERIFIED = "VERIFIED", "Verified"
    PENDING = "PENDING", "Pending Review"
    EXPIRED = "EXPIRED", "Expired"


class Driver(BaseModel):
    full_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=30)
    email = models.EmailField(blank=True, default="")
    license_number = models.CharField(max_length=50, unique=True)
    license_expiry = models.DateField(null=True, blank=True)
    national_id_type = models.CharField(max_length=30, default="NIN")
    national_id_number = models.CharField(max_length=60, blank=True, default="")
    kyc_status = models.CharField(max_length=20, choices=KYCStatus.choices, default=KYCStatus.VERIFIED)
    guarantor_name = models.CharField(max_length=120, blank=True, default="")
    guarantor_phone = models.CharField(max_length=30, blank=True, default="")
    home_address = models.TextField(blank=True, default="")
    photo_url = models.CharField(max_length=500, blank=True, default="")
    assigned_vehicle = models.ForeignKey(
        Vehicle, on_delete=models.SET_NULL, null=True, blank=True, related_name="drivers"
    )
    status = models.CharField(max_length=20, choices=DriverStatus.choices, default=DriverStatus.ON_DUTY)
    completed_runs = models.PositiveIntegerField(default=0)

    def __str__(self):
        return self.full_name


class LocationPoint(BaseModel):
    """Exact GPS coordinate breadcrumb for a shipment and/or fleet vehicle."""

    shipment = models.ForeignKey(
        Shipment, on_delete=models.CASCADE, null=True, blank=True, related_name="location_points"
    )
    vehicle = models.ForeignKey(
        Vehicle, on_delete=models.SET_NULL, null=True, blank=True, related_name="location_points"
    )
    latitude = models.FloatField()
    longitude = models.FloatField()
    speed_kmh = models.PositiveSmallIntegerField(default=0)
    heading_deg = models.PositiveSmallIntegerField(default=0)
    location_label = models.CharField(max_length=180, blank=True, default="")
    recorded_by = models.CharField(max_length=80, default="GPS Telemetry")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"({self.latitude:.4f}, {self.longitude:.4f}) - {self.location_label}"


class InvoiceStatus(models.TextChoices):
    UNPAID = "UNPAID", "Unpaid"
    PARTIAL = "PARTIAL", "Partially Paid"
    PAID = "PAID", "Paid"
    OVERDUE = "OVERDUE", "Overdue"
    VOID = "VOID", "Void"


class Invoice(BaseModel):
    shipment = models.OneToOneField(
        Shipment, on_delete=models.CASCADE, related_name="invoice"
    )
    invoice_number = models.CharField(max_length=40, unique=True, editable=False)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    fuel_surcharge = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    insurance_fee = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    tax_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    amount_paid = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    status = models.CharField(max_length=20, choices=InvoiceStatus.choices, default=InvoiceStatus.UNPAID)
    due_date = models.DateField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    payment_method = models.CharField(max_length=30, default="ONLINE")
    notes = models.TextField(blank=True, default="")

    def save(self, *args, **kwargs):
        if not self.invoice_number:
            stamp = timezone.now().strftime("%y%m%d")
            code = uuid.uuid4().hex[:5].upper()
            self.invoice_number = f"INV-{stamp}-{code}"
        super().save(*args, **kwargs)

    @property
    def balance_due(self):
        return max(0, float(self.total_amount) - float(self.amount_paid))

    def __str__(self):
        return f"{self.invoice_number} ({self.status})"


class ExpenseCategory(models.TextChoices):
    FUEL = "FUEL", "Fuel & Energy"
    MAINTENANCE = "MAINTENANCE", "Fleet Maintenance"
    CUSTOMS = "CUSTOMS", "Customs & Duties"
    PORT_FEE = "PORT_FEE", "Port & Terminal Fees"
    PAYROLL = "PAYROLL", "Driver Allowance"
    INSURANCE = "INSURANCE", "Cargo & Fleet Insurance"
    HUB_OPS = "HUB_OPS", "Hub Operations"


class Expense(BaseModel):
    category = models.CharField(max_length=20, choices=ExpenseCategory.choices, default=ExpenseCategory.FUEL)
    vendor = models.CharField(max_length=140)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    reference = models.CharField(max_length=60, blank=True, default="")
    vehicle = models.ForeignKey(Vehicle, on_delete=models.SET_NULL, null=True, blank=True, related_name="expenses")
    shipment = models.ForeignKey(Shipment, on_delete=models.SET_NULL, null=True, blank=True, related_name="expenses")
    incurred_on = models.DateField(default=timezone.now)
    notes = models.TextField(blank=True, default="")

    def __str__(self):
        return f"{self.category} - {self.vendor} ({self.amount})"


class DispatchMessage(BaseModel):
    channel = models.CharField(max_length=40, default="general")
    sender_name = models.CharField(max_length=80)
    sender_role = models.CharField(max_length=40, default="Dispatcher")
    shipment_ref = models.CharField(max_length=50, blank=True, default="")
    body = models.TextField()
    priority = models.CharField(max_length=16, default="NORMAL")

    def __str__(self):
        return f"[{self.channel}] {self.sender_name}: {self.body[:40]}"


class AuditLog(BaseModel):
    actor = models.CharField(max_length=80)
    action = models.CharField(max_length=80)
    target = models.CharField(max_length=120)
    details = models.TextField(blank=True, default="")

    def __str__(self):
        return f"{self.actor} {self.action} {self.target}"