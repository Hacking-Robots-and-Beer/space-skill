# space-skill

OpenClaw skill och Home Assistant-integration för att följa vad som händer på himlen just nu – ISS-position, månfas, soluppgång/nedgång, aurora Kp-index, synliga planeter och aktuella höjdpunkter från [illvet.se](https://illvet.se/universum/stjarnor/stjarnhimlen/stjarnhimlen-nu).

---

## Vad den gör

- **ISS** – realtidsposition (latitud/longitud)
- **Måne** – fas, belysningsprocent, månuppgång och månedgång
- **Sol** – soluppgång och solnedgång
- **Aurora** – senaste Kp-index från NOAA SWPC med aktivitetsnivå (low/moderate/high/storm)
- **Synliga planeter** – vilka planeter som är synliga i kväll
- **Himmelshöjdpunkter** – aktuella spektakulära fenomen (kometer, nebulosor, stjärnhopar m.m.) scrapade från illvet.se

Ingen API-nyckel krävs. All data hämtas live från öppna gratis-API:er.

---

## Datakällor

| Data | Källa |
|---|---|
| ISS-position | [api.open-notify.org](http://api.open-notify.org/iss-now.json) |
| Månfas, sol- och månuppgång, planeter | [aa.usno.navy.mil](https://aa.usno.navy.mil/api/rstt/oneday) (U.S. Navy) |
| Aurora Kp-index | [NOAA SWPC](https://services.swpc.noaa.gov/json/planetary_k_index_1m.json) |
| Aktuella himmelshöjdpunkter | [illvet.se](https://illvet.se/universum/stjarnor/stjarnhimlen/stjarnhimlen-nu) |

---

## Krav

- `python3`
- Miljövariabler (valfria): `SPACE_LAT`, `SPACE_LON` (standard: Stockholm 59.33, 18.07)

Python-paketet `requests` bundlas i `skills/space/local/`.

---

## Installation

Kopiera eller symlänka `skills/space/` till din OpenClaw workspace:

```bash
cp -r skills/space ~/.openclaw/skills/
# eller symlänk:
ln -s $(pwd)/skills/space ~/.openclaw/skills/space
```

---

## Användning

### I OpenClaw

```
/space
```

### Direkt via CLI

```bash
# Standardplats (Stockholm)
python3 skills/space/space.py

# Anpassad plats
python3 skills/space/space.py --lat 57.70 --lon 11.97

# Via miljövariabler
SPACE_LAT=57.70 SPACE_LON=11.97 python3 skills/space/space.py
```

---

## Output-exempel

```json
{
  "iss": {
    "latitude": -50.6,
    "longitude": -142.8
  },
  "moon": {
    "phase": "Waning Crescent",
    "illumination_pct": 14,
    "moonrise": "04:42",
    "moonset": "11:39"
  },
  "sun": {
    "sunrise": "05:05",
    "sunset": "16:50"
  },
  "aurora": {
    "kp_index": 2.0,
    "level": "low"
  },
  "planets_visible": ["Venus", "Jupiter"],
  "sky_highlights": [
    {
      "title": "Komet från solsystemets yttersta regioner kommer nära jorden",
      "date_hint": "19 mars",
      "description": "I mars 2024 lade den polske astronomen Kacper Wierzchoś märke till en liten prick..."
    }
  ],
  "location": { "lat": 59.33, "lon": 18.07 }
}
```

---

## Home Assistant-integration

Kopiera `homeassistant/custom_components/space/` till din HA `custom_components/`-mapp och starta om HA. Lägg sedan till integrationen via UI (Inställningar → Integrationer → Lägg till → Space).

### Sensorer

| Sensor | Enhet | Beskrivning |
|---|---|---|
| Moon Phase | — | Månfasnamn |
| Moon Illumination | % | Belysningsprocent |
| Moonrise / Moonset | — | Tider |
| ISS Latitude / Longitude | ° | Realtidsposition |
| ISS Next Pass | min | Minuter till nästa överflyg (ej tillgänglig) |
| Aurora Kp Index | — | Senaste Kp-värde |
| Visible Planets | — | Kommaseparerad lista |
| Sunrise / Sunset | — | Tider |
| Sky Highlights | events | Antal aktuella höjdpunkter + fullständig lista som attribut |

Uppdateringsintervall: **15 minuter**.

---

## Filstruktur

```
space-skill/
├── README.md
├── skills/
│   └── space/
│       ├── SKILL.md                           # OpenClaw skill-definition
│       ├── space.py                           # Python CLI-skript
│       └── local/
│           └── lib/python3/site-packages/     # bundlade Python-paket
└── homeassistant/
    └── custom_components/
        └── space/
            ├── __init__.py
            ├── manifest.json
            ├── const.py
            ├── coordinator.py
            ├── config_flow.py
            ├── sensor.py
            └── translations/
                └── en.json
```
