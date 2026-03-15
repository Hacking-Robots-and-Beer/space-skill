# Space Skill

**Emoji:** 🔭
**Name:** `space`

## Description

Provides real-time astronomy data: ISS position and next pass time, moon phase and rise/set times, sunrise/sunset, aurora Kp index, and visible planets. Great for telescope planning and aurora watching.

## Requirements

- `python3`
- `requests` (`pip install requests`)

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `SPACE_LAT` | `59.33` | Observer latitude (default: Stockholm) |
| `SPACE_LON` | `18.07` | Observer longitude (default: Stockholm) |

## Usage

```
python3 skills/space/space.py [--lat LAT] [--lon LON]
```

Priority order: CLI args → env vars → Stockholm defaults.

## Output

Returns JSON with ISS position, moon data, sun times, aurora index, and visible planets.

## Workflow

1. Run `space.py` with observer coordinates
2. Parse the JSON output
3. Format a human-readable summary

Example summary:
```
🔭 Space Report for Stockholm (59.33°N, 18.07°E)

🛰️ ISS: currently at 12.3°N, 45.6°E — next pass in 42 minutes
🌕 Moon: Waxing Gibbous (73% illuminated) — rises 21:14, sets 07:32
☀️ Sun: rises 06:47, sets 18:23
🌌 Aurora: Kp 2.3 (low activity)
🪐 Visible planets tonight: Venus, Jupiter
```
