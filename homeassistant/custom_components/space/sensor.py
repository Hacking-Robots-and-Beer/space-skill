"""Sensor platform for the Space integration."""
from __future__ import annotations

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_LAT, CONF_LON, DOMAIN
from .coordinator import SpaceCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: SpaceCoordinator = hass.data[DOMAIN][entry.entry_id]
    lat = entry.data[CONF_LAT]
    lon = entry.data[CONF_LON]

    device_info = DeviceInfo(
        identifiers={(DOMAIN, entry.unique_id or entry.entry_id)},
        name=f"Space – {lat}/{lon}",
        manufacturer="Open APIs",
        model="ISS + Moon + Aurora",
    )

    async_add_entities(
        [
            SpaceSensor(coordinator, entry, device_info, "moon_phase", "Moon Phase",
                        None, "mdi:moon-waxing-gibbous",
                        lambda d: d["moon"]["phase"]),
            SpaceSensor(coordinator, entry, device_info, "moon_illumination", "Moon Illumination",
                        "%", "mdi:brightness-percent",
                        lambda d: d["moon"]["illumination_pct"],
                        SensorStateClass.MEASUREMENT),
            SpaceSensor(coordinator, entry, device_info, "moonrise", "Moonrise",
                        None, "mdi:moon-waxing-gibbous",
                        lambda d: d["moon"]["moonrise"]),
            SpaceSensor(coordinator, entry, device_info, "moonset", "Moonset",
                        None, "mdi:moon-waning-crescent",
                        lambda d: d["moon"]["moonset"]),
            SpaceSensor(coordinator, entry, device_info, "iss_latitude", "ISS Latitude",
                        "°", "mdi:satellite-variant",
                        lambda d: d["iss"].get("latitude"),
                        SensorStateClass.MEASUREMENT),
            SpaceSensor(coordinator, entry, device_info, "iss_longitude", "ISS Longitude",
                        "°", "mdi:satellite-variant",
                        lambda d: d["iss"].get("longitude"),
                        SensorStateClass.MEASUREMENT),
            SpaceSensor(coordinator, entry, device_info, "iss_next_pass", "ISS Next Pass",
                        "min", "mdi:satellite-variant",
                        lambda d: d["iss"].get("next_pass_minutes"),
                        SensorStateClass.MEASUREMENT),
            SpaceSensor(coordinator, entry, device_info, "aurora_kp", "Aurora Kp Index",
                        None, "mdi:aurora",
                        lambda d: d["aurora"]["kp_index"],
                        SensorStateClass.MEASUREMENT),
            SpaceSensor(coordinator, entry, device_info, "visible_planets", "Visible Planets",
                        None, "mdi:telescope",
                        lambda d: ", ".join(d["planets_visible"]) if d["planets_visible"] else "None"),
            SpaceSensor(coordinator, entry, device_info, "sunrise", "Sunrise",
                        None, "mdi:weather-sunset-up",
                        lambda d: d["sun"]["sunrise"]),
            SpaceSensor(coordinator, entry, device_info, "sunset", "Sunset",
                        None, "mdi:weather-sunset-down",
                        lambda d: d["sun"]["sunset"]),
            SkyHighlightsSensor(coordinator, entry, device_info),
        ]
    )


class SpaceSensor(CoordinatorEntity[SpaceCoordinator], SensorEntity):
    """A single Space sensor."""

    def __init__(
        self,
        coordinator: SpaceCoordinator,
        entry: ConfigEntry,
        device_info: DeviceInfo,
        key: str,
        name: str,
        unit: str | None,
        icon: str,
        value_fn,
        state_class: SensorStateClass | None = None,
    ) -> None:
        super().__init__(coordinator)
        self._key = key
        self._value_fn = value_fn
        self._attr_name = name
        self._attr_unique_id = f"{entry.unique_id or entry.entry_id}_{key}"
        self._attr_native_unit_of_measurement = unit
        self._attr_icon = icon
        self._attr_state_class = state_class
        self._attr_device_info = device_info

    @property
    def native_value(self):
        if self.coordinator.data is None:
            return None
        try:
            return self._value_fn(self.coordinator.data)
        except (KeyError, TypeError):
            return None


class SkyHighlightsSensor(CoordinatorEntity[SpaceCoordinator], SensorEntity):
    """Sensor that exposes sky highlights from illvet.se.

    State = number of current highlights.
    Extra state attributes contain the full list for use in automations/templates.
    """

    _attr_icon = "mdi:telescope"
    _attr_name = "Sky Highlights"

    def __init__(
        self,
        coordinator: SpaceCoordinator,
        entry: ConfigEntry,
        device_info: DeviceInfo,
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.unique_id or entry.entry_id}_sky_highlights"
        self._attr_device_info = device_info

    @property
    def native_value(self) -> int | None:
        if self.coordinator.data is None:
            return None
        return len(self.coordinator.data.get("sky_highlights", []))

    @property
    def native_unit_of_measurement(self) -> str:
        return "events"

    @property
    def extra_state_attributes(self) -> dict:
        if self.coordinator.data is None:
            return {}
        highlights = self.coordinator.data.get("sky_highlights", [])
        # Expose both the structured list and a plain text summary
        summary_lines = []
        for h in highlights:
            line = h["title"]
            if h.get("date_hint"):
                line += f" ({h['date_hint']})"
            summary_lines.append(line)
        return {
            "highlights": highlights,
            "summary": "\n".join(summary_lines),
        }
