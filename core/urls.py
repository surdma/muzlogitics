from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("logistic.urls")),
    path("__reload__/", include("django_browser_reload.urls")),
]

# if settings.DEBUG:
#     urlpatterns += []


urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
