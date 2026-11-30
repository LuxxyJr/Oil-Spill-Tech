import os
from datetime import datetime

import requests

TOKEN_URL = "https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token"
CATALOG_URL = "https://sh.dataspace.copernicus.eu/api/v1/catalog/1.0.0/search"


def get_access_token() -> str:
    client_id = os.environ.get("SH_CLIENT_ID")
    client_secret = os.environ.get("SH_CLIENT_SECRET")
    if not client_id or not client_secret:
        raise RuntimeError("Set SH_CLIENT_ID and SH_CLIENT_SECRET in .env or environment variables.")

    resp = requests.post(
        TOKEN_URL,
        data={
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": client_secret,
        },
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


def search_sentinel1(bbox, start_iso: str, end_iso: str, limit: int = 10):
    token = get_access_token()
    payload = {
        "bbox": bbox,
        "datetime": f"{start_iso}/{end_iso}",
        "collections": ["sentinel-1-grd"],
        "limit": limit,
        "query": {
            "sar:instrument_mode": {"eq": "IW"},
            "sar:polarizations": {"contains": "VV"},
        },
    }
    resp = requests.post(
        CATALOG_URL,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        json=payload,
        timeout=60,
    )
    resp.raise_for_status()
    products = []
    for feature in resp.json().get("features", []):
        props = feature.get("properties", {})
        products.append({
            "id": feature.get("id"),
            "datetime": props.get("datetime"),
            "platform": props.get("platform"),
            "polarizations": props.get("sar:polarizations"),
            "instrument_mode": props.get("sar:instrument_mode"),
            "bbox": feature.get("bbox"),
        })
    return sorted(products, key=lambda p: p.get("datetime") or "", reverse=True)


def parse_scene_datetime(scene_name: str) -> str | None:
    parts = scene_name.split("_")
    for part in parts:
        if "T" not in part:
            continue
        try:
            return datetime.strptime(part[:15], "%Y%m%dT%H%M%S").strftime("%Y-%m-%dT%H:%M:%SZ")
        except ValueError:
            continue
    return None

