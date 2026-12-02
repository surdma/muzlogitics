# logistic/callbacks.py
from django.db.models import Sum


def dashboard_callback(request, context):
    from .models import Shipment, Shipper, Receiver

    total_shipments = Shipment.objects.count()
    enroute_count = Shipment.objects.filter(status="ENROUTE").count()
    delivered_count = Shipment.objects.filter(status="DELIVERED").count()
    total_revenue = Shipment.objects.aggregate(total=Sum("total_freight"))["total"] or 0

    context.update(
        {
            "title": "On the Go Operations",
            "total_shipments": total_shipments,
            "enroute_count": enroute_count,
            "delivered_count": delivered_count,
            "total_revenue": total_revenue,
            "shipper_count": Shipper.objects.count(),
            "receiver_count": Receiver.objects.count(),
        }
    )
    return context


def environment_callback(request):
    return ["On the Go · Active", "success"]


def badge_callback(request):
    from .models import Shipment

    return Shipment.objects.count()


def permission_callback(request):
    return request.user.has_perm("logistic.view_shipment")


def environment_title_prefix_callback(request):
    return "[On the Go] "
