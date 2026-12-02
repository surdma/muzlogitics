import json
from django.conf import settings
from django.db.utils import OperationalError, ProgrammingError
from .models import SiteConfiguration


def site_config(request):
    try:
        config = SiteConfiguration.get_solo()
        pricing_json = json.dumps(config.to_pricing_dict())
    except (OperationalError, ProgrammingError):
        config = SiteConfiguration()
        pricing_json = json.dumps(config.to_pricing_dict())

    raw_token = (config.mapbox_access_token or "").strip() or getattr(
        settings, "MAPBOX_ACCESS_TOKEN", ""
    )
    is_public_token = raw_token.startswith("pk.")

    return {
        "site_config": config,
        "site_pricing_json": pricing_json,
        "mapbox_token": raw_token if is_public_token else "",
        "mapbox_token_is_secret": raw_token.startswith("sk."),
        "mapbox_style": config.mapbox_style or "mapbox://styles/mapbox/dark-v11",
    }
