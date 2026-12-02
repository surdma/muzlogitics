# admin.py
from django.contrib import admin
from .models import Shipper, Receiver, Shipment, Package, ShipmentHistory, FAQ, SiteConfiguration
from unfold.admin import ModelAdmin, TabularInline
from django.contrib import admin
from django.contrib.admin import SimpleListFilter
from django.utils.html import format_html
from django.urls import reverse
from django.http import HttpResponse, HttpResponseRedirect
import csv
from django.utils import timezone
from django.db.models import Count


# Custom Filter for Shipment Status
class ShipmentStatusFilter(SimpleListFilter):
    title = "Status"
    parameter_name = "status"

    def lookups(self, request, model_admin):
        return (
            ("pending", "Pending"),
            ("enroute", "Enroute"),
            ("delivered", "Delivered"),
        )

    def queryset(self, request, queryset):
        if self.value() == "pending":
            return queryset.filter(status="PENDING")
        if self.value() == "enroute":
            return queryset.filter(status="ENROUTE")
        if self.value() == "delivered":
            return queryset.filter(status="DELIVERED")
        return queryset


# Custom Action to Mark Shipment as Delivered
def mark_as_delivered(modeladmin, request, queryset):
    queryset.update(status="DELIVERED", expected_delivery_date=timezone.now())


mark_as_delivered.short_description = "Mark selected shipments as delivered"


# Custom Action to Export Shipments to CSV
def export_to_csv(modeladmin, request, queryset):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="shipments_export.csv"'
    writer = csv.writer(response)
    writer.writerow(
        [
            "Tracking Number",
            "Shipper",
            "Receiver",
            "Origin",
            "Destination",
            "Weight",
            "Status",
            "Total Freight",
        ]
    )
    for shipment in queryset:
        writer.writerow(
            [
                shipment.tracking_number,
                shipment.shipper.name,
                shipment.receiver.name,
                shipment.origin,
                shipment.destination,
                shipment.weight,
                shipment.status,
                shipment.total_freight,
            ]
        )
    return response


export_to_csv.short_description = "Export selected shipments to CSV"


# Shipper Admin
@admin.register(Shipper)
class ShipperAdmin(ModelAdmin):
    list_display = (
        "name",
        "phone",
        "address_preview",
    )
    list_filter = ("name",)
    search_fields = ("name", "phone")
    fields = ("name", "address", "phone")

    def address_preview(self, obj):
        return format_html("<pre>{}</pre>", obj.address)

    address_preview.short_description = "Address"

    def save_model(self, request, obj, form, change):
        if not obj.created_at:
            obj.created_at = timezone.now()
        super().save_model(request, obj, form, change)

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


# Receiver Admin
@admin.register(Receiver)
class ReceiverAdmin(ModelAdmin):
    list_display = (
        "name",
        "phone",
        "address_preview",
    )
    search_fields = ("name", "phone")
    fields = ("name", "address", "phone")

    def address_preview(self, obj):
        return format_html("<pre>{}</pre>", obj.address)

    address_preview.short_description = "Address"

    def save_model(self, request, obj, form, change):
        if not obj.created_at:
            obj.created_at = timezone.now()
        super().save_model(request, obj, form, change)

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


# Shipment Admin with Inline Packages
class PackageInline(TabularInline):
    model = Package
    extra = 1
    fields = (
        "price",
        "quantity",
        "piece_type",
        "description",
        "length",
        "width",
        "height",
        "weight",
    )
    readonly_fields = ()

# Shipment Admin with Inline Packages
class HistoryInline(TabularInline):
    model = ShipmentHistory
    extra = 1
   

@admin.register(Shipment)
class ShipmentAdmin(ModelAdmin):
    list_display = (
        "tracking_number",
        "shipper",
        "receiver",
        "origin",
        "destination",
        "weight",
        "status",
        "total_freight",
        "expected_delivery_date",
    )
    list_filter = (ShipmentStatusFilter, "shipment_mode", "payment_mode", "pick_up_on")
    search_fields = (
        "tracking_number",
        "shipper__name",
        "receiver__name",
        "origin",
        "destination",
    )
    date_hierarchy = "pick_up_on"
    list_per_page = 25
    actions = [mark_as_delivered, export_to_csv]
    inlines = [PackageInline, HistoryInline]
    fieldsets = (
        (
            "Delivery Info",
            {
                "fields": (
                    "shipper",
                    "receiver",
                )
            },
        ),
        (
            "Shipment Details",
            {
                "fields": (
                    "tracking_number",
                    "origin",
                    "destination",
                    "weight",
                    "product",
                    "total_freight",
                    "package_count",
                )
            },
        ),
        (
            "Logistics Info",
            {
                "fields": (
                    "carrier",
                    "shipment_mode",
                    "quantity",
                    "payment_mode",
                )
            },
        ),
        (
            "Timeline",
            {"fields": ("pick_up_on", "departure_on", "expected_delivery_date")},
        ),
        ("Status and Notes", {"fields": ("status", "comments")}),
    )
    readonly_fields = ("tracking_number",)
    list_editable = ("status",)

    def get_readonly_fields(self, request, obj=None):
        if obj and obj.status == "DELIVERED":
            return self.readonly_fields + (
                "shipper",
                "receiver",
                "origin",
                "destination",
                "weight",
                "product",
                "total_freight",
                "carrier",
                "shipment_mode",
                "quantity",
                "carrier_reference_no",
                "payment_mode",
                "pick_up_on",
                "departure_on",
                "expected_delivery_date",
                "comments",
            )
        return self.readonly_fields

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser and (not obj or obj.status != "DELIVERED")


# Package Admin
@admin.register(Package)
class PackageAdmin(ModelAdmin):
    list_display = (
        "shipment",
        "quantity",
        "piece_type",
        "weight",
        "length",
        "width",
        "height",
    )
    list_filter = ("shipment__status",)
    search_fields = ("shipment__tracking_number", "piece_type", "description")
    fields = (
        "shipment",
        "quantity",
        "piece_type",
        "description",
        "length",
        "width",
        "height",
        "weight",
    )
    list_editable = ("quantity", "weight")


# ShipmentHistory Admin
@admin.register(ShipmentHistory)
class ShipmentHistoryAdmin(ModelAdmin):
    list_display = ("timestamp", "location", "status", "updated_by", "remarks_preview")
    list_filter = ("status", "location")
    search_fields = ("shipment__tracking_number", "location", "updated_by")
    fields = ("shipment", "timestamp", "location", "status", "updated_by", "remarks")

    def remarks_preview(self, obj):
        return format_html(
            "<pre>{}</pre>", obj.remarks if obj.remarks else "No remarks"
        )

    remarks_preview.short_description = "Remarks"

    def has_add_permission(self, request):
        return False  # Prevent manual addition; history is auto-generated


@admin.register(FAQ)
class FAQAdmin(ModelAdmin):
    list_display = ("title", "description")


@admin.register(SiteConfiguration)
class SiteConfigurationAdmin(ModelAdmin):
    list_display = ("brand_name", "brand_tagline", "contact_email", "updated_at")
    fieldsets = (
        ("Brand & Logo", {"fields": ("brand_name", "brand_tagline", "logo_url", "announcement_enabled", "announcement_text")}),
        ("Consumer Hero Content", {"fields": ("hero_eyebrow", "hero_headline_line1", "hero_headline_line2", "hero_subtitle", "hero_cta_primary", "hero_cta_secondary")}),
        ("Pricing & Rate Calculator", {"fields": ("currency_symbol", "rate_near_region", "rate_domestic", "rate_international", "pickup_fee", "per_kg_domestic", "per_kg_international", "fragile_fee", "express_domestic_fee", "express_intl_fee", "insurance_fee", "packaging_fee")}),
        ("Contact & Socials", {"fields": ("contact_email", "contact_phone", "hub_address", "instagram_url")}),
    )

    def has_add_permission(self, request):
        return not SiteConfiguration.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False