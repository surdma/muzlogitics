from django.urls import path
from .views import home, service, about, shipment, contact, faq

urlpatterns = [
    path("", home, name="index"),
    path("service", service, name="service"),
    path("about", about, name="about"),
    path("shipment", shipment, name="shipment"),
    path("contact", contact, name="contact"),
    path("faq", faq, name="faq"),
]
