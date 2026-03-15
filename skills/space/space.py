#!/usr/bin/env python3
"""Space skill: fetches ISS position, moon phase, aurora Kp index, visible planets,
and current sky highlights from illvet.se."""

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone

import requests

DEFAULT_LAT = 59.33  # Stockholm
DEFAULT_LON = 18.07

TIMEOUT = 10


def fetch_iss(lat: float, lon: float) -> dict:
    """Fetch ISS current position and next pass time."""
    position = {}
    next_pass_minutes = None

    try:
        r = requests.get("http://api.open-notify.org/iss-now.json", timeout=TIMEOUT)
        r.raise_for_status()
        data = r.json()
        pos = data["iss_position"]
        position = {
            "latitude": float(pos["latitude"]),
            "longitude": float(pos["longitude"]),
        }
    except Exception as e:
        print(f"Warning: ISS position fetch failed: {e}", file=sys.stderr)

    try:
        r = requests.get(
            f"http://api.open-notify.org/iss-pass.json?lat={lat}&lon={lon}&n=1",
            timeout=TIMEOUT,
        )
        r.raise_for_status()
        data = r.json()
        passes = data.get("response", [])
        if passes:
            rise_time = passes[0]["risetime"]
            now = datetime.now(timezone.utc).timestamp()
            next_pass_minutes = max(0, round((rise_time - now) / 60))
    except Exception as e:
        print(f"Warning: ISS pass fetch failed: {e}", file=sys.stderr)

    return {**position, "next_pass_minutes": next_pass_minutes}


def fetch_moon_and_sun(lat: float, lon: float) -> dict:
    """Fetch moon phase, rise/set times, sun times, and planet visibility from USNO."""
    today = datetime.now().strftime("%Y-%m-%d")
    url = f"https://aa.usno.navy.mil/api/rstt/oneday?date={today}&coords={lat},{lon}"

    moon = {"phase": None, "illumination_pct": None, "moonrise": None, "moonset": None}
    sun = {"sunrise": None, "sunset": None}
    planets_visible = []

    try:
        r = requests.get(url, timeout=TIMEOUT)
        r.raise_for_status()
        data = r.json()

        properties = data.get("properties", {})
        data_section = properties.get("data", {})

        # Sun rise/set
        sun_data = data_section.get("sundata", [])
        for entry in sun_data:
            phen = entry.get("phen", "")
            time_str = entry.get("time", "")
            if phen == "Rise":
                sun["sunrise"] = time_str
            elif phen == "Set":
                sun["sunset"] = time_str

        # Moon phase + rise/set
        moon_data = data_section.get("moondata", [])
        for entry in moon_data:
            phen = entry.get("phen", "")
            time_str = entry.get("time", "")
            if phen == "Rise":
                moon["moonrise"] = time_str
            elif phen == "Set":
                moon["moonset"] = time_str

        cur_phase = data_section.get("curphase", "")
        if cur_phase:
            moon["phase"] = cur_phase

        fracillum = data_section.get("fracillum", "")
        if fracillum:
            try:
                moon["illumination_pct"] = int(fracillum.replace("%", "").strip())
            except ValueError:
                pass

        # Visible planets (those that rise but don't set before they rise — crude but OK)
        closestphase = data_section.get("closestphase", {})
        # Planet data: look at planet rise/set in the closestphase area — not in rstt
        # Instead use planet names from the "planets" key if present
        planet_data = data_section.get("planets", [])
        for planet in planet_data:
            name = planet.get("name", "")
            events = planet.get("events", [])
            has_rise = any(e.get("phen") == "Rise" for e in events)
            if has_rise and name:
                planets_visible.append(name)

    except Exception as e:
        print(f"Warning: USNO API fetch failed: {e}", file=sys.stderr)

    return {"moon": moon, "sun": sun, "planets_visible": planets_visible}


def fetch_illvet_highlights() -> list[dict]:
    """Scrape current sky highlights from illvet.se/stjarnhimlen-nu.

    Returns a list of event dicts:
      { "title": str, "date_hint": str|None, "description": str }
    """
    url = "https://illvet.se/universum/stjarnor/stjarnhimlen/stjarnhimlen-nu"
    headers = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}
    events = []

    try:
        r = requests.get(url, headers=headers, timeout=TIMEOUT)
        r.raise_for_status()
        html = r.text

        # Strip scripts and styles
        html = re.sub(r"<script[^>]*>.*?</script>", "", html, flags=re.DOTALL)
        html = re.sub(r"<style[^>]*>.*?</style>", "", html, flags=re.DOTALL)

        # Find the "Speciella fenomen" section — everything after it contains event h2s with IDs
        special_start = html.find('Speciella fenomen')
        if special_start == -1:
            return events
        html_events = html[special_start:]

        # Each event is an <h2 id="...">title</h2> followed by paragraphs
        # The id contains a slugified version of "Title – date"
        # We want h2 elements that have an id attribute (those are the event headings)
        h2_pattern = re.compile(
            r'<h2\s+id="([^"]+)"[^>]*>(.*?)</h2>(.*?)(?=<h2\s+id="|$)',
            re.DOTALL,
        )

        def strip_tags(s: str) -> str:
            s = re.sub(r"<!--.*?-->", "", s, flags=re.DOTALL)
            s = re.sub(r"<[^>]+>", " ", s)
            s = s.replace("&copy;", "©")
            s = re.sub(r"&[a-z]+;", " ", s)
            return re.sub(r"\s+", " ", s).strip()

        for m in h2_pattern.finditer(html_events):
            raw_title = strip_tags(m.group(2))
            if not raw_title or "Gör så här" in raw_title:
                continue

            # Extract optional date hint from title (e.g. "– 19 mars" or "– Mitten av mars")
            date_hint = None
            date_match = re.search(r"–\s*(.+)$", raw_title)
            if date_match:
                date_hint = date_match.group(1).strip()
                title = raw_title[: date_match.start()].strip()
            else:
                title = raw_title

            # Grab the first 2 <p> blocks as description, skipping photo credits
            body = m.group(3)
            paras = re.findall(r"<p[^>]*>(.*?)</p>", body, re.DOTALL)
            desc_parts = []
            for p in paras:
                clean = strip_tags(p)
                # Skip paragraphs that are just a photo credit (© Name)
                if clean and not re.match(r"^©", clean):
                    desc_parts.append(clean)
                if len(desc_parts) >= 2:
                    break
            description = " ".join(desc_parts)

            if title:
                events.append(
                    {"title": title, "date_hint": date_hint, "description": description}
                )

    except Exception as e:
        print(f"Warning: illvet.se scrape failed: {e}", file=sys.stderr)

    return events


def fetch_aurora() -> dict:
    """Fetch latest Kp index from NOAA SWPC."""
    try:
        r = requests.get(
            "https://services.swpc.noaa.gov/json/planetary_k_index_1m.json",
            timeout=TIMEOUT,
        )
        r.raise_for_status()
        data = r.json()
        if data:
            # Last entry is most recent
            latest = data[-1]
            kp = float(latest.get("kp_index", 0))
            if kp < 3:
                level = "low"
            elif kp < 5:
                level = "moderate"
            elif kp < 7:
                level = "high"
            else:
                level = "storm"
            return {"kp_index": kp, "level": level}
    except Exception as e:
        print(f"Warning: Aurora fetch failed: {e}", file=sys.stderr)

    return {"kp_index": None, "level": None}


def main():
    parser = argparse.ArgumentParser(description="Fetch space/astronomy data")
    parser.add_argument("--lat", type=float, default=None, help="Observer latitude")
    parser.add_argument("--lon", type=float, default=None, help="Observer longitude")
    args = parser.parse_args()

    lat = args.lat
    if lat is None:
        lat = float(os.environ.get("SPACE_LAT", DEFAULT_LAT))

    lon = args.lon
    if lon is None:
        lon = float(os.environ.get("SPACE_LON", DEFAULT_LON))

    iss = fetch_iss(lat, lon)
    astro = fetch_moon_and_sun(lat, lon)
    aurora = fetch_aurora()
    highlights = fetch_illvet_highlights()

    result = {
        "iss": iss,
        "moon": astro["moon"],
        "sun": astro["sun"],
        "aurora": aurora,
        "planets_visible": astro["planets_visible"],
        "sky_highlights": highlights,
        "location": {"lat": lat, "lon": lon},
    }

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
