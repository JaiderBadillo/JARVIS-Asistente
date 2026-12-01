"""Application launching and quitting (macOS first; Linux and Windows best-effort)."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
from pathlib import Path
from typing import Annotated

from .registry import skill

# Spoken name -> real application name. Keys are lower-case.
ALIASES: dict[str, str] = {
    "chrome": "Google Chrome",
    "google chrome": "Google Chrome",
    "browser": "Safari",
    "vscode": "Visual Studio Code",
    "vs code": "Visual Studio Code",
    "code": "Visual Studio Code",
    "visual studio": "Visual Studio Code",
    "terminal": "Terminal",
    "iterm": "iTerm",
    "finder": "Finder",
    "settings": "System Settings",
    "system preferences": "System Settings",
    "preferences": "System Settings",
    "calculator": "Calculator",
    "calendar": "Calendar",
    "mail": "Mail",
    "email": "Mail",
    "messages": "Messages",
    "imessage": "Messages",
    "facetime": "FaceTime",
    "notes": "Notes",
    "reminders": "Reminders",
    "music": "Music",
    "apple music": "Music",
    "photos": "Photos",
    "preview": "Preview",
    "text edit": "TextEdit",
    "textedit": "TextEdit",
    "activity monitor": "Activity Monitor",
    "app store": "App Store",
    "maps": "Maps",
    "spotify": "Spotify",
    "slack": "Slack",
    "discord": "Discord",
    "zoom": "zoom.us",
    "obsidian": "Obsidian",
    "cursor": "Cursor",
    "claude": "Claude",
    "chatgpt": "ChatGPT",
    "notion": "Notion",
    "excel": "Microsoft Excel",
    "word": "Microsoft Word",
    "powerpoint": "Microsoft PowerPoint",
    "outlook": "Microsoft Outlook",
    "teams": "Microsoft Teams",
    "firefox": "Firefox",
    "safari": "Safari",
    "arc": "Arc",
    "brave": "Brave Browser",
    "docker": "Docker",
    "postman": "Postman",
    "figma": "Figma",
    "canva": "Canva",
    "whatsapp": "WhatsApp",
    "telegram": "Telegram",
    "1password": "1Password",
    "quicktime": "QuickTime Player",
    "keynote": "Keynote",
    "pages": "Pages",
    "numbers": "Numbers",
    "xcode": "Xcode",
}

# Spoken name (Spanish/English) -> something Windows can launch directly.
WIN_APPS: dict[str, str] = {
    "calculadora": "calc", "calculator": "calc", "calc": "calc",
    "bloc de notas": "notepad", "bloc de nota": "notepad", "notas": "notepad", "notepad": "notepad",
    "paint": "mspaint", "explorador": "explorer", "explorador de archivos": "explorer", "archivos": "explorer",
    "cmd": "cmd", "consola": "cmd", "terminal": "wt", "powershell": "powershell",
    "configuración": "ms-settings:", "configuracion": "ms-settings:", "ajustes": "ms-settings:",
    "administrador de tareas": "taskmgr", "chrome": "chrome", "google chrome": "chrome", "edge": "msedge",
    "firefox": "firefox", "word": "winword", "excel": "excel", "powerpoint": "powerpnt", "spotify": "spotify",
    "whatsapp": "whatsapp:", "codex": "shell:AppsFolder\\OpenAI.Codex_2p2nqsd0c76g0!App", "outlook": "outlook", "teams": "msteams:", "discord": "discord", "vscode": "code",
}

APP_DIRS = ["/Applications", "/System/Applications", "/System/Applications/Utilities", str(Path.home() / "Applications")]


def _clean(name: str) -> str:
    name = name.strip().strip("'\"").rstrip(".!?")
    for suffix in (" app", " application", " for me", " please"):
        if name.lower().endswith(suffix):
            name = name[: -len(suffix)]
    for prefix in ("the ", "my ", "el ", "la ", "los ", "las ", "un ", "una ", "mi "):
        if name.lower().startswith(prefix):
            name = name[len(prefix):]
    return name.strip()


def resolve_app_name(name: str) -> str:
    """Map a spoken app name to the app's real name (aliases, then installed apps, then as-is)."""
    clean = _clean(name)
    low = clean.lower()
    if low in ALIASES:
        return ALIASES[low]
    matches = find_installed_apps(clean, limit=1)
    if matches:
        return matches[0]
    return clean


_WIN_APPS_CACHE: dict[str, str] = {}


def _win_start_apps() -> dict[str, str]:
    """Windows Start-menu apps (classic and Store): name -> AppID. Cached for the session."""
    if not _WIN_APPS_CACHE:
        try:
            out = subprocess.run(["powershell", "-NoProfile", "-Command",
                                  "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-StartApps | ForEach-Object { $_.Name + '|' + $_.AppID }"],
                                 capture_output=True, text=True, encoding="utf-8", timeout=30).stdout
            for line in out.splitlines():
                name, _, app_id = line.partition("|")
                if name.strip() and app_id.strip():
                    _WIN_APPS_CACHE[name.strip()] = app_id.strip()
        except (OSError, subprocess.SubprocessError):
            pass
    return _WIN_APPS_CACHE


def find_installed_apps(query: str, limit: int = 10) -> list[str]:
    """Case-insensitive substring match against installed apps (macOS app folders, Windows Start menu)."""
    q = query.lower().strip()
    if platform.system() == "Windows":
        names = [n for n in _win_start_apps() if q in n.lower()]
        return sorted(names, key=lambda n: (n.lower() != q, not n.lower().startswith(q), len(n)))[:limit]
    if platform.system() != "Darwin":
        return []
    found: list[str] = []
    for d in APP_DIRS:
        p = Path(d)
        if not p.is_dir():
            continue
        try:
            for entry in sorted(p.iterdir()):
                if entry.suffix == ".app" and q in entry.stem.lower() and entry.stem not in found:
                    found.append(entry.stem)
        except PermissionError:
            continue
    # exact-ish matches first
    found.sort(key=lambda n: (n.lower() != q, not n.lower().startswith(q), len(n)))
    return found[:limit]


@skill()
def open_app(name: Annotated[str, "Application name as the user said it, e.g. 'Safari', 'Spotify', 'VS Code'."]) -> str:
    """Open (launch or bring to front) an application on this computer."""
    app = resolve_app_name(name)
    system = platform.system()
    if system == "Darwin":
        r = subprocess.run(["open", "-a", app], capture_output=True, text=True)
        if r.returncode == 0:
            return f"Opened {app}."
        suggestions = find_installed_apps(_clean(name), limit=3)
        if suggestions:
            return f"I couldn't open '{app}'. Did you mean: {', '.join(suggestions)}?"
        return f"I couldn't find an application called '{app}'."
    if system == "Windows":
        try:
            target = WIN_APPS.get(_clean(name).lower())
            if not target:
                app_id = _win_start_apps().get(app)
                target = (app_id if os.path.isabs(app_id) else "shell:AppsFolder\\" + app_id) if app_id else app
            os.startfile(target)  # type: ignore[attr-defined]
            return f"Opened {app}."
        except OSError as e:
            return f"I couldn't open '{app}': {e}"
    # Linux: try the command name, then xdg-open
    exe = shutil.which(app) or shutil.which(app.lower().replace(" ", "-"))
    if exe:
        subprocess.Popen([exe], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return f"Opened {app}."
    return f"I couldn't find an application called '{app}'."


@skill()
def quit_app(name: Annotated[str, "Application name to quit, e.g. 'Spotify'."]) -> str:
    """Quit (close) a running application gracefully."""
    app = resolve_app_name(name)
    system = platform.system()
    if system == "Darwin":
        script = f'tell application "{app}" to quit'
        r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=15)
        if r.returncode == 0:
            return f"Quit {app}."
        return f"I couldn't quit {app}: {r.stderr.strip() or 'unknown error'}"
    if system == "Windows":
        r = subprocess.run(["taskkill", "/IM", f"{app}.exe", "/F"], capture_output=True, text=True)
        return f"Quit {app}." if r.returncode == 0 else f"I couldn't quit {app}."
    r = subprocess.run(["pkill", "-f", "-i", app], capture_output=True, text=True)
    return f"Quit {app}." if r.returncode == 0 else f"I couldn't find a running process for {app}."


@skill()
def find_app(query: Annotated[str, "Partial application name to look for, e.g. 'photo'."]) -> str:
    """List installed applications whose name contains the query. Use when unsure an app exists."""
    matches = find_installed_apps(query, limit=10)
    if not matches:
        return f"No installed application matches '{query}'."
    return "Installed apps matching: " + ", ".join(matches) + "."


@skill()
def running_apps() -> str:
    """List the applications currently running (macOS)."""
    if platform.system() != "Darwin":
        return "Listing running apps is only supported on macOS right now."
    script = 'tell application "System Events" to get name of every process whose background only is false'
    r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=15)
    if r.returncode != 0:
        return f"I couldn't list running apps: {r.stderr.strip()}"
    names = [n.strip() for n in r.stdout.split(",") if n.strip()]
    return "Running: " + ", ".join(names) + "."
