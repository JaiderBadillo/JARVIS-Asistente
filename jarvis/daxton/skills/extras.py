"""Windows machine control (volume, media, lock, desktop, clipboard) and the weather. No extra packages: ctypes + Open-Meteo."""

from __future__ import annotations

import ctypes
import os
import platform
import subprocess
from typing import Annotated

import httpx

from .registry import skill

WIN = platform.system() == "Windows"
_VK = {"volume_up": 0xAF, "volume_down": 0xAE, "mute": 0xAD, "play_pause": 0xB3, "next": 0xB0, "previous": 0xB1}


def tap_key(name: str, times: int = 1) -> None:
    for _ in range(times):
        ctypes.windll.user32.keybd_event(_VK[name], 0, 0, 0)
        ctypes.windll.user32.keybd_event(_VK[name], 0, 2, 0)


def win_set_volume(level: int) -> str:
    tap_key("volume_down", 50)  # each press is 2%: go to zero, then up
    tap_key("volume_up", round(level / 2))
    return "Muted." if level == 0 else f"Volume set to {level} percent."


@skill()
def volume_change(direction: Annotated[str, "'up', 'down' or 'mute' (toggles mute)."],
                  steps: Annotated[int, "How many 2% steps for up/down (5 = about 10%)."] = 5) -> str:
    """Raise or lower the volume a bit, or toggle mute (Windows)."""
    if not WIN:
        return "Only implemented for Windows."
    d = direction.lower().strip()
    if d == "mute":
        tap_key("mute")
        return "Mute toggled."
    if d not in ("up", "down"):
        return "Error: direction must be up, down or mute."
    tap_key("volume_" + d, max(1, min(int(steps), 50)))
    return f"Volume {d}."


@skill()
def media_control(action: Annotated[str, "'play_pause', 'next' or 'previous'."]) -> str:
    """Control the music or video that is playing (Spotify, YouTube, any player): play, pause, next or previous track (Windows)."""
    if not WIN:
        return "Only implemented for Windows."
    a = action.lower().strip().replace(" ", "_")
    if a not in ("play_pause", "next", "previous"):
        return "Error: action must be play_pause, next or previous."
    tap_key(a)
    return {"play_pause": "Play/pause sent.", "next": "Next track.", "previous": "Previous track."}[a]


@skill()
def lock_screen() -> str:
    """Lock the computer (Windows)."""
    if not WIN:
        return "Only implemented for Windows."
    ctypes.windll.user32.LockWorkStation()
    return "Locking the computer."


@skill()
def show_desktop() -> str:
    """Minimize all windows and show the desktop (Windows). Call again to bring them back."""
    if not WIN:
        return "Only implemented for Windows."
    u = ctypes.windll.user32
    u.keybd_event(0x5B, 0, 0, 0)
    u.keybd_event(0x44, 0, 0, 0)
    u.keybd_event(0x44, 0, 2, 0)
    u.keybd_event(0x5B, 0, 2, 0)
    return "Desktop toggled."


@skill()
def read_clipboard() -> str:
    """Read the text the user last copied to the clipboard (Windows)."""
    if not WIN:
        return "Only implemented for Windows."
    r = subprocess.run(["powershell", "-NoProfile", "-Command", "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-Clipboard -Raw"],
                       capture_output=True, text=True, encoding="utf-8", timeout=10)
    return (r.stdout.strip()[:1500]) or "The clipboard is empty."


@skill()
def copy_to_clipboard(text: Annotated[str, "Text to put on the clipboard."]) -> str:
    """Copy text to the clipboard so the user can paste it (Windows)."""
    if not WIN:
        return "Only implemented for Windows."
    subprocess.run(["powershell", "-NoProfile", "-Command", "Set-Clipboard -Value ([Console]::In.ReadToEnd())"],
                   input=text, text=True, encoding="utf-8", timeout=10)
    return "Copied."


_WMO = {0: "despejado", 1: "mayormente despejado", 2: "parcialmente nublado", 3: "nublado", 45: "con niebla", 48: "con niebla",
        51: "llovizna ligera", 53: "llovizna", 55: "llovizna fuerte", 61: "lluvia ligera", 63: "lluvia", 65: "lluvia fuerte",
        80: "chubascos ligeros", 81: "chubascos", 82: "chubascos fuertes", 95: "tormenta", 96: "tormenta con granizo",
        99: "tormenta con granizo"}


@skill()
def get_weather(city: Annotated[str, "City name, e.g. 'Bucaramanga'. Empty uses the user's own city."] = "") -> str:
    """Current weather and today's forecast for a city: temperature, conditions, humidity, rain chance. One call answers any weather question."""
    place = (city or os.environ.get("USER_LOCATION", "")).strip()
    if not place:
        return "Error: no city given and USER_LOCATION is not set."
    name, _, rest = place.partition(",")
    try:
        geo = httpx.get("https://geocoding-api.open-meteo.com/v1/search", timeout=8,
                        params={"name": name.strip(), "count": 5, "language": "es"}).json().get("results") or []
        if not geo:
            return f"I couldn't find a city called {name.strip()}."
        want = [x.strip().lower() for x in rest.split(",") if x.strip()]
        g = next((x for x in geo if want and any(w in (x.get("admin1", "") + " " + x.get("country", "")).lower() for w in want)), geo[0])
        w = httpx.get("https://api.open-meteo.com/v1/forecast", timeout=8, params={
            "latitude": g["latitude"], "longitude": g["longitude"], "timezone": "auto", "forecast_days": 1,
            "current": "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m",
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max"}).json()
    except Exception as e:
        return f"Error: weather service failed: {e}"
    c, d = w["current"], w["daily"]
    cond = _WMO.get(c["weather_code"], "variable")
    return (f"{g['name']}: {c['temperature_2m']:.0f} °C ahora (sensación {c['apparent_temperature']:.0f}), {cond}, "
            f"humedad {c['relative_humidity_2m']}%, viento {c['wind_speed_10m']:.0f} km/h. Hoy: máxima "
            f"{d['temperature_2m_max'][0]:.0f}, mínima {d['temperature_2m_min'][0]:.0f}, "
            f"probabilidad de lluvia {d['precipitation_probability_max'][0]}%.")
