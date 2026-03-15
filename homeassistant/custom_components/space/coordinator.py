"""Data coordinator for the Space integration."""
from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta, timezone

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import CONF_LAT, CONF_LON, DOMAIN, UPDATE_INTERVAL_MINUTES

_LOGGER = logging.getLogger(__name__)

TIMEOUT = aiohttp.ClientTimeout(total=15)


_ILLVET_URL = "https://illvet.se/universum/stjarnor/stjarnhimlen/stjarnhimlen-nu"
_ILLVET_HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}


class SpaceCoordinator(DataUpdateCoordinator):
    """Fetches ISS, moon, aurora, planet data, and illvet.se highlights."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(minutes=UPDATE_INTERVAL_MINUTES),
        )
        self.lat: float = entry.data[CONF_LAT]
        self.lon: float = entry.data[CONF_LON]

    async def _async_update_data(self) -> dict:
        try:
            async with aiohttp.ClientSession(timeout=TIMEOUT) as session:
                iss = await self._fetch_iss(session)
                astro = await self._fetch_moon_and_sun(session)
                aurora = await self._fetch_aurora(session)
                highlights = await self._fetch_illvet_highlights(session)
        except aiohttp.ClientError as err:
            raise UpdateFailed(f"Network error: {err}") from err

        return {
            "iss": iss,
            "moon": astro["moon"],
            "sun": astro["sun"],
            "aurora": aurora,
            "planets_visible": astro["planets_visible"],
            "sky_highlights": highlights,
        }

    async def _fetch_iss(self, session: aiohttp.ClientSession) -> dict:
        position = {}
        next_pass_minutes = None

        try:
            async with session.get("http://api.open-notify.org/iss-now.json") as r:
                r.raise_for_status()
                data = await r.json()
                pos = data["iss_position"]
                position = {
                    "latitude": float(pos["latitude"]),
                    "longitude": float(pos["longitude"]),
                }
        except Exception as e:
            _LOGGER.warning("ISS position fetch failed: %s", e)

        try:
            url = f"http://api.open-notify.org/iss-pass.json?lat={self.lat}&lon={self.lon}&n=1"
            async with session.get(url) as r:
                r.raise_for_status()
                data = await r.json()
                passes = data.get("response", [])
                if passes:
                    rise_time = passes[0]["risetime"]
                    now = datetime.now(timezone.utc).timestamp()
                    next_pass_minutes = max(0, round((rise_time - now) / 60))
        except Exception as e:
            _LOGGER.warning("ISS pass fetch failed: %s", e)

        return {**position, "next_pass_minutes": next_pass_minutes}

    async def _fetch_moon_and_sun(self, session: aiohttp.ClientSession) -> dict:
        today = datetime.now().strftime("%Y-%m-%d")
        url = f"https://aa.usno.navy.mil/api/rstt/oneday?date={today}&coords={self.lat},{self.lon}"

        moon = {"phase": None, "illumination_pct": None, "moonrise": None, "moonset": None}
        sun = {"sunrise": None, "sunset": None}
        planets_visible: list[str] = []

        try:
            async with session.get(url) as r:
                r.raise_for_status()
                data = await r.json()

                properties = data.get("properties", {})
                data_section = properties.get("data", {})

                sun_data = data_section.get("sundata", [])
                for entry in sun_data:
                    phen = entry.get("phen", "")
                    time_str = entry.get("time", "")
                    if phen == "Rise":
                        sun["sunrise"] = time_str
                    elif phen == "Set":
                        sun["sunset"] = time_str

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

                planet_data = data_section.get("planets", [])
                for planet in planet_data:
                    name = planet.get("name", "")
                    events = planet.get("events", [])
                    has_rise = any(e.get("phen") == "Rise" for e in events)
                    if has_rise and name:
                        planets_visible.append(name)

        except Exception as e:
            _LOGGER.warning("USNO API fetch failed: %s", e)

        return {"moon": moon, "sun": sun, "planets_visible": planets_visible}

    async def _fetch_aurora(self, session: aiohttp.ClientSession) -> dict:
        try:
            url = "https://services.swpc.noaa.gov/json/planetary_k_index_1m.json"
            async with session.get(url) as r:
                r.raise_for_status()
                data = await r.json()
                if data:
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
            _LOGGER.warning("Aurora fetch failed: %s", e)

        return {"kp_index": None, "level": None}

    async def _fetch_illvet_highlights(self, session: aiohttp.ClientSession) -> list[dict]:
        """Scrape current sky highlights from illvet.se."""
        events: list[dict] = []
        try:
            async with session.get(_ILLVET_URL, headers=_ILLVET_HEADERS) as r:
                r.raise_for_status()
                html = await r.text()

            html = re.sub(r"<script[^>]*>.*?</script>", "", html, flags=re.DOTALL)
            html = re.sub(r"<style[^>]*>.*?</style>", "", html, flags=re.DOTALL)

            special_start = html.find("Speciella fenomen")
            if special_start == -1:
                return events
            html_events = html[special_start:]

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

                date_hint = None
                date_match = re.search(r"–\s*(.+)$", raw_title)
                if date_match:
                    date_hint = date_match.group(1).strip()
                    title = raw_title[: date_match.start()].strip()
                else:
                    title = raw_title

                body = m.group(3)
                paras = re.findall(r"<p[^>]*>(.*?)</p>", body, re.DOTALL)
                desc_parts = []
                for p in paras:
                    clean = strip_tags(p)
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
            _LOGGER.warning("illvet.se scrape failed: %s", e)

        return events
