"""Skills found in other JARVIS projects that this one lacked: brightness, YouTube playback, typing, shortcuts,
windows, power, network/disk info, looking at the screen, news, currency, WhatsApp/e-mail drafts, mute by voice."""

from __future__ import annotations

import base64
import ctypes
import io
import os
import platform
import re
import socket
import subprocess
import time
import urllib.parse
import webbrowser
import xml.etree.ElementTree as ET
from typing import Annotated

import httpx

from .context import SkillContext
from .registry import skill

WIN = platform.system() == "Windows"
_NOT_WIN = "Only implemented for Windows."


def _ps(command: str, timeout: int = 15) -> str:
    r = subprocess.run(["powershell", "-NoProfile", "-Command", "[Console]::OutputEncoding=[Text.Encoding]::UTF8; " + command],
                       capture_output=True, text=True, encoding="utf-8", timeout=timeout)
    return (r.stdout or r.stderr).strip()


# ------------------------------------------------------------------ keyboard
_VK = {"ctrl": 0x11, "control": 0x11, "alt": 0x12, "shift": 0x10, "win": 0x5B, "windows": 0x5B, "enter": 0x0D, "tab": 0x09,
       "esc": 0x1B, "escape": 0x1B, "space": 0x20, "backspace": 0x08, "delete": 0x2E, "supr": 0x2E, "up": 0x26, "down": 0x28,
       "left": 0x25, "right": 0x27, "home": 0x24, "end": 0x23, "pageup": 0x21, "pagedown": 0x22, "printscreen": 0x2C}
_VK.update({f"f{i}": 0x6F + i for i in range(1, 13)})


def press(combo: str) -> None:
    """'ctrl+shift+t' -> press the keys in order, release in reverse."""
    codes = []
    for k in combo.lower().replace(" ", "").split("+"):
        if k in _VK:
            codes.append(_VK[k])
        elif len(k) == 1 and k.isalnum():
            codes.append(ord(k.upper()))
        else:
            raise ValueError(f"unknown key '{k}'")
    user32 = ctypes.windll.user32
    for c in codes:
        user32.keybd_event(c, 0, 0, 0)
    for c in reversed(codes):
        user32.keybd_event(c, 0, 2, 0)


@skill()
def press_keys(combo: Annotated[str, "Keys joined by '+', e.g. 'ctrl+t' (new tab), 'ctrl+w' (close tab), 'alt+tab', 'win+d', 'ctrl+s', 'ctrl+z', 'win+up' (maximize)."]) -> str:
    """Press a keyboard shortcut in the active window (new tab, close tab, save, undo, copy, paste, maximize, switch window...)."""
    if not WIN:
        return _NOT_WIN
    try:
        press(combo)
    except ValueError as e:
        return f"Error: {e}"
    return f"Pressed {combo}."


@skill()
def type_text(text: Annotated[str, "Exactly what to type, with accents and punctuation."]) -> str:
    """Type text into the active window, where the cursor is (dictation). Handles accents and ñ."""
    if not WIN:
        return _NOT_WIN
    subprocess.run(["powershell", "-NoProfile", "-Command", "Set-Clipboard -Value ([Console]::In.ReadToEnd())"],
                   input=text, text=True, encoding="utf-8", timeout=10)
    time.sleep(0.15)
    press("ctrl+v")  # paste instead of key-by-key so accents and ñ come out right in any keyboard layout
    return "Typed."


# ------------------------------------------------------------------ windows
@skill()
def switch_to_window(name: Annotated[str, "Part of the window title or app name, e.g. 'Chrome', 'Word', 'Codex'."]) -> str:
    """Bring an open window to the front."""
    if not WIN:
        return _NOT_WIN
    out = _ps("$p = Get-Process | Where-Object { $_.MainWindowTitle -and ($_.MainWindowTitle -like '*%s*' -or $_.ProcessName -like '*%s*') } "
              "| Select-Object -First 1; if ($p) { (New-Object -ComObject WScript.Shell).AppActivate($p.Id) | Out-Null; $p.MainWindowTitle }"
              % (name.replace("'", ""), name.replace("'", "")))
    return f"Switched to {out}." if out else f"No open window matches '{name}'."


@skill()
def list_open_windows() -> str:
    """List the apps/windows that are open right now (what is running)."""
    if not WIN:
        return _NOT_WIN
    out = _ps("Get-Process | Where-Object { $_.MainWindowTitle } | ForEach-Object { $_.ProcessName + ': ' + $_.MainWindowTitle }")
    return "Open windows:\n" + out[:1500] if out else "No open windows."


@skill()
def close_active_window(confirmed: Annotated[bool, "True only after the user confirmed closing the window."] = False) -> str:
    """Close the window in front (Alt+F4). Ask the user first, then call with confirmed=true."""
    if not WIN:
        return _NOT_WIN
    if not confirmed:
        return "Ask the user to confirm closing the active window first."
    press("alt+f4")
    return "Window closed."


# ------------------------------------------------------------------ display / power
@skill()
def set_brightness(level: Annotated[int, "Screen brightness 0-100."]) -> str:
    """Set the laptop screen brightness."""
    if not WIN:
        return _NOT_WIN
    level = max(0, min(int(level), 100))
    out = _ps(f"(Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightnessMethods | Select-Object -First 1)"
              f" | Invoke-CimMethod -MethodName WmiSetBrightness -Arguments @{{Timeout=1; Brightness={level}}} | Out-Null; 'ok'")
    return f"Brightness set to {level} percent." if out.endswith("ok") else "This screen does not allow brightness control."


@skill()
def get_brightness() -> str:
    """Tell the current screen brightness."""
    if not WIN:
        return _NOT_WIN
    out = _ps("(Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightness | Select-Object -First 1).CurrentBrightness")
    return f"Brightness is at {out} percent." if out.isdigit() else "Couldn't read the brightness."


@skill()
def power_action(action: Annotated[str, "'shutdown', 'restart', 'sleep', 'hibernate' or 'cancel' (cancels a pending shutdown/restart)."],
                 confirmed: Annotated[bool, "True only after the user explicitly said yes to this action."] = False) -> str:
    """Shut down, restart, sleep or hibernate the computer. ALWAYS ask the user to confirm first, then call with confirmed=true."""
    if not WIN:
        return _NOT_WIN
    a = action.lower().strip()
    if a == "cancel":
        subprocess.run(["shutdown", "/a"], capture_output=True)
        return "Pending shutdown cancelled."
    if a not in ("shutdown", "restart", "sleep", "hibernate"):
        return "Error: action must be shutdown, restart, sleep, hibernate or cancel."
    if not confirmed:
        return f"Ask the user to confirm '{a}' first."
    if a == "shutdown":
        subprocess.run(["shutdown", "/s", "/t", "30"], capture_output=True)
        return "Shutting down in 30 seconds. Say 'cancel' to stop it."
    if a == "restart":
        subprocess.run(["shutdown", "/r", "/t", "30"], capture_output=True)
        return "Restarting in 30 seconds. Say 'cancel' to stop it."
    if a == "hibernate":
        subprocess.Popen(["shutdown", "/h"])
        return "Hibernating."
    subprocess.Popen(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"])
    return "Going to sleep."


# ------------------------------------------------------------------ info
@skill()
def network_info() -> str:
    """The computer's local and public IP address, approximate location, and whether there is internet."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local = s.getsockname()[0]
        s.close()
    except OSError:
        return "No network connection."
    try:
        j = httpx.get("https://ipinfo.io/json", timeout=6).json()
        return f"Internet OK. Local IP {local}, public IP {j.get('ip')}, near {j.get('city')}, {j.get('region')}, {j.get('country')}."
    except Exception:
        return f"Local IP {local}; couldn't reach the internet to get the public IP."


@skill()
def disk_space() -> str:
    """Free and total space on each drive."""
    import psutil
    parts = []
    for p in psutil.disk_partitions(all=False):
        try:
            u = psutil.disk_usage(p.mountpoint)
        except OSError:
            continue
        parts.append(f"{p.mountpoint} {u.free / 1e9:.0f} GB free of {u.total / 1e9:.0f} GB")
    return "; ".join(parts) or "Couldn't read the drives."


@skill()
def look_at_screen(question: Annotated[str, "What the user wants to know about the screen, e.g. 'what does this error mean?'."] = "Describe what is on the screen.") -> str:
    """Look at the user's screen and answer a question about it (read an error, describe a window, summarise what is shown)."""
    key = os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY")
    if not key:
        return "Error: looking at the screen needs GOOGLE_API_KEY (Gemini) in .env."
    from PIL import ImageGrab
    img = ImageGrab.grab()
    img.thumbnail((1600, 1600))
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "JPEG", quality=80)
    data = base64.b64encode(buf.getvalue()).decode()
    try:
        r = httpx.post("https://generativelanguage.googleapis.com/v1beta/openai/chat/completions", timeout=60,
                       headers={"Authorization": f"Bearer {key}"},
                       json={"model": os.environ.get("VISION_MODEL", "gemini-3.5-flash-lite"), "messages": [{"role": "user", "content": [
                           {"type": "text", "text": question + " Responde en español, breve."},
                           {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{data}"}}]}]})
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"].strip()
    except Exception as e:
        return f"Error: couldn't analyse the screen: {e}"


@skill()
def news_headlines(topic: Annotated[str, "Topic, e.g. 'tecnología', 'Colombia', 'deportes'. Empty for top news."] = "",
                   count: Annotated[int, "How many headlines (1-8)."] = 5) -> str:
    """Latest news headlines in Spanish (Google News, Colombia edition), optionally about a topic."""
    params = "hl=es-419&gl=CO&ceid=CO:es-419"
    url = (f"https://news.google.com/rss/search?q={urllib.parse.quote(topic)}&{params}" if topic.strip()
           else f"https://news.google.com/rss?{params}")
    try:
        root = ET.fromstring(httpx.get(url, timeout=8, follow_redirects=True).content)
    except Exception as e:
        return f"Error: news service failed: {e}"
    items = root.findall(".//item")[: max(1, min(int(count or 5), 8))]
    if not items:
        return "No news found."
    return "Headlines:\n" + "\n".join(f"- {i.findtext('title')}" for i in items)


@skill()
def convert_currency(amount: Annotated[float, "Amount of money."], from_currency: Annotated[str, "ISO code, e.g. USD."],
                     to_currency: Annotated[str, "ISO code, e.g. COP."]) -> str:
    """Convert money between currencies with today's exchange rate (e.g. dollars to Colombian pesos)."""
    f, t = from_currency.upper().strip(), to_currency.upper().strip()
    try:
        rates = httpx.get(f"https://open.er-api.com/v6/latest/{f}", timeout=8).json()["rates"]
        return f"{amount:,.2f} {f} = {amount * rates[t]:,.2f} {t} (today's rate)."
    except Exception as e:
        return f"Error: couldn't get the exchange rate: {e}"


# ------------------------------------------------------------------ media / messages
@skill()
def play_youtube(query: Annotated[str, "Song, artist or video to play, e.g. 'Shakira Hips Don't Lie'."]) -> str:
    """Play a song or video on YouTube right away (opens the first result, not a search page)."""
    try:
        html = httpx.get("https://www.youtube.com/results", params={"search_query": query}, timeout=8,
                         headers={"Accept-Language": "es"}).text
        m = re.search(r'"videoId":"([\w-]{11})"', html)
    except Exception:
        m = None
    url = f"https://www.youtube.com/watch?v={m.group(1)}" if m else \
        "https://www.youtube.com/results?search_query=" + urllib.parse.quote(query)
    webbrowser.open(url)
    return f"Playing {query} on YouTube." if m else f"Opened YouTube results for {query}."


@skill()
def whatsapp_message(phone: Annotated[str, "Phone number with country code, digits only, e.g. 573001234567."],
                     text: Annotated[str, "Message text."]) -> str:
    """Open WhatsApp with a message ready for a phone number; the USER presses send (nothing is sent automatically)."""
    digits = re.sub(r"\D", "", phone)
    if len(digits) < 8:
        return "Error: I need the full phone number with country code."
    os.startfile(f"whatsapp://send?phone={digits}&text={urllib.parse.quote(text)}") if WIN else \
        webbrowser.open(f"https://wa.me/{digits}?text={urllib.parse.quote(text)}")
    return "WhatsApp is open with the message ready; press send to send it."


@skill()
def email_draft(to: Annotated[str, "Recipient e-mail address."], subject: Annotated[str, "Subject."],
                body: Annotated[str, "Message body."]) -> str:
    """Open a Gmail draft ready to review; the USER presses send (nothing is sent automatically)."""
    q = urllib.parse.urlencode({"view": "cm", "to": to, "su": subject, "body": body})
    webbrowser.open(f"https://mail.google.com/mail/?{q}")
    return "The e-mail draft is open in Gmail; review it and press send."


@skill()
def stop_listening(ctx: SkillContext = None) -> str:
    """Mute: stop listening and talking until the user presses Ctrl+Alt+J or the panel's MUTE button. Use for 'deja de escuchar', 'silencio', 'desactívate'."""
    ctx.set_muted(True)
    return "Muted. Press Ctrl+Alt+J to wake me again."
