"""Royal Mail live delivery tracking: the Bettermile widget behind royalmail.com's "View live tracking" button.

Only has data while the parcel is on a van; otherwise it answers 404. The postcode unlocks the private view.
"""
from datetime import datetime
from urllib.parse import quote

import httpx

API = "https://api.gls-rtt.com/v1/tenant/royalmail-uk/parcel"
# The API only answers requests that say they come from the page embedding the widget.
HEADERS = {"x-original-hostname": "www.royalmail.com", "x-original-referrer-hostname": "www.royalmail.com",
           "x-original-utm-source": "royalmail-uk-website", "Content-Type": "application/json"}


def _local(v) -> datetime | None:
    if isinstance(v, (int, float)):
        return datetime.fromtimestamp(v / 1000)
    if isinstance(v, str) and v:
        return datetime.fromisoformat(v.replace("Z", "+00:00")).astimezone().replace(tzinfo=None)
    return None


def window(data: dict) -> dict | None:
    """{day, from, to, stops} from a live tracking response, or None when it gives no time slot."""
    status = data.get("status") or {}
    frm, to = _local(status.get("etaTimestampMin")), _local(status.get("etaTimestampMax"))
    if not to:
        return None
    return {"day": to.date().isoformat(), "from": frm and frm.strftime("%H:%M"), "to": to.strftime("%H:%M"),
            "stops": status.get("remainingStops")}


def live(number: str, postcode: str | None) -> dict | None:
    url = f"{API}/{quote(number)}" + (f"/{quote(postcode)}" if postcode else "")
    r = httpx.get(url, headers=HEADERS, timeout=20)
    if r.status_code == 404:  # not on a van right now
        return None
    r.raise_for_status()
    return window(r.json())
