"""Royal Mail live delivery slot: the API behind royalmail.com's "View live tracking" page.

The page and its API sit behind Akamai bot protection, so curl_cffi poses as Chrome. The page hands out
the guest session cookie, CSRF token and API key the API wants.
"""
import json
import re
from datetime import datetime
from urllib.parse import quote

from curl_cffi import requests

PAGE = "https://www.royalmail.com/tools/live-tracking?id={}"


def _local(iso: str) -> datetime:
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone().replace(tzinfo=None)


def window(data: dict) -> dict | None:
    """{day, from, to, stops} from a tracking.get result, or None when it gives no time slot."""
    w = data.get("deliveryWindow") or {}
    if not w.get("endTime"):
        return None
    frm, to = w.get("startTime") and _local(w["startTime"]), _local(w["endTime"])
    return {"day": to.date().isoformat(), "from": frm and frm.strftime("%H:%M"), "to": to.strftime("%H:%M"),
            "stops": data.get("stopsAway")}


def live(number: str) -> dict | None:
    s = requests.Session(impersonate="chrome")
    page = s.get(PAGE.format(quote(number)), timeout=20)
    page.raise_for_status()
    meta = dict(re.findall(r'<meta name="([\w-]+)" content="([^"]*)"', page.text))
    inp = quote(json.dumps({"0": {"json": {"id": number, "refresh": False}}}))
    r = s.get(f"{meta['bff-trpc-endpoint']}/tracking.get?batch=1&input={inp}", timeout=20,
              headers={"X-TRPC-Source": "browser-batch", "X-CSRF-Token": meta["csrf-token"],
                       "Ocp-Apim-Subscription-Key": meta["bff-apim-subscription-key"],
                       "Origin": "https://www.royalmail.com", "Referer": page.url})
    r.raise_for_status()
    res = r.json()[0]
    if "error" in res:  # no live data for this parcel (not on a van, not eligible)
        return None
    return window(res["result"]["data"]["json"]["data"])
