"""Local file search (Spotlight on macOS, `find` elsewhere)."""

from __future__ import annotations

import os
import platform
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Annotated

from .registry import skill

SEARCH_ROOTS = ["Desktop", "Documents", "Downloads", "Pictures", "Movies", "Music"]


def _find_with_spotlight(query: str, limit: int) -> list[str]:
    r = subprocess.run(["mdfind", "-name", query], capture_output=True, text=True, timeout=20)
    paths = [p for p in r.stdout.splitlines() if p.strip()]
    home = str(Path.home())
    # Prefer files under the home folder, then the rest
    paths.sort(key=lambda p: (not p.startswith(home), len(p)))
    return paths[:limit]


def _find_with_walk(query: str, limit: int, after: float | None, before: float | None, folder: str) -> list[tuple[float, str]]:
    """Walk the user's folders (pure Python: works on Windows). Returns (timestamp, path), newest first.

    The timestamp is the creation time on Windows (when a download landed), else the modification time.
    """
    home = Path.home()
    roots = [home / folder] if folder and (home / folder).is_dir() else [home / r for r in SEARCH_ROOTS if (home / r).is_dir()] or [home]
    q = query.lower()
    skip = {"node_modules", ".git", "__pycache__", "AppData", ".venv"}
    deadline = time.time() + 20  # shortcut: gives up after 20 s on huge folders, narrow with `folder` if that happens
    found: list[tuple[float, str]] = []
    for root in roots:
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in skip and not d.startswith(".")]
            for name in dirnames + filenames:
                if q and q not in name.lower():
                    continue
                path = os.path.join(dirpath, name)
                try:
                    st = os.stat(path)
                except OSError:
                    continue
                ts = st.st_ctime if platform.system() == "Windows" else st.st_mtime
                if (after is not None and ts < after) or (before is not None and ts > before):
                    continue
                found.append((ts, path))
            if time.time() > deadline:
                break
    found.sort(reverse=True)
    return found[:limit]


def _parse_when(text: str) -> float | None:
    text = (text or "").strip()
    if not text:
        return None
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt).timestamp()
        except ValueError:
            pass
    raise ValueError(f"use the format YYYY-MM-DD or YYYY-MM-DD HH:MM, not '{text}'")


@skill()
def find_files(
    query: Annotated[str, "Part of the file or folder name to look for, e.g. 'budget 2026'. Empty to search only by date."] = "",
    after: Annotated[str, "Only items created/changed after this local time: 'YYYY-MM-DD' or 'YYYY-MM-DD HH:MM'. Optional."] = "",
    before: Annotated[str, "Only items created/changed before this local time, same format. Optional."] = "",
    folder: Annotated[str, "Folder under the home directory to search, e.g. 'Downloads'. Empty searches the usual folders."] = "",
    limit: Annotated[int, "Maximum number of results (1-20)."] = 8,
) -> str:
    """Find files or folders by name and/or by date and time (e.g. what was downloaded this morning between 06:00 and 08:00). Newest first."""
    q = query.strip().strip("'\"")
    n = max(1, min(int(limit or 8), 20))
    try:
        t_after, t_before = _parse_when(after), _parse_when(before)
    except ValueError as e:
        return f"Error: {e}"
    if not q and t_after is None and t_before is None:
        return "Error: I need part of a file name or a date range to search for."
    try:
        if platform.system() == "Darwin" and q and t_after is None and t_before is None and not folder:
            hits = [(0.0, p) for p in _find_with_spotlight(q, n)]
        else:
            hits = _find_with_walk(q, n, t_after, t_before, folder.strip())
    except Exception as e:
        return f"Error: file search failed: {e}"
    if not hits:
        return "I didn't find any files matching that."
    home = str(Path.home())
    shown = [(f"{datetime.fromtimestamp(ts):%Y-%m-%d %H:%M} " if ts else "") + p.replace(home, "~", 1) for ts, p in hits]
    return f"Found {len(shown)}: " + "; ".join(shown)
