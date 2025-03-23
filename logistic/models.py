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
    
    price = MoneyField(max_digits=14, decimal_places=2, default_currency='USD', default=0)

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

    def __str__(self):
        return f"History {self.status} at {self.location} for {self.shipment.tracking_number}"


class FAQ(BaseModel):
    title = models.CharField(max_length=250)
    description = models.TextField()
    
    def __str__(self):
        return self.title