# logistics/callbacks.py
from django.contrib.admin.utils import reverse
from django.utils.translation import gettext_lazy as _
from django.urls import reverse_lazy
from django.templatetags.static import static


def dashboard_callback(request, context):
    """
    Callback to prepare custom variables for the index template used as a dashboard.
    """
    context.update(
        {
            "title": "Logistics Dashboard",  # Custom variable for templates/admin/index.html
            "total_shipments": (
                request.user.shipments.count()
                if hasattr(request.user, "shipments")
                else 0
            ),
        }
    )
    return context


def environment_callback(request):
    """
    Returns environment name and color type for the header label.
    """
    return ["Production", "success"]  # Example: "success" for green, adjust as needed


def badge_callback(request):
    """
    Returns a badge number for the Dashboard link (e.g., total shipments).
    """
    from .models import Shipment

    return Shipment.objects.count()


def permission_callback(request):
    """
    Custom permission check for tabs.
    """
    return request.user.has_perm("logistics.view_shipment")


def environment_title_prefix_callback(request):
    """
    Returns a prefix for the title tag based on the environment.
    """
    return "[Prod] "  # Example prefix
