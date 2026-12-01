"""Global Windows hotkeys (work from any app): Ctrl+Alt+J mutes/unmutes listening, Ctrl+Alt+K stops the voice."""

from __future__ import annotations

import ctypes
import logging
import platform
import threading
from ctypes import wintypes

log = logging.getLogger(__name__)

MOD_ALT, MOD_CONTROL, MOD_NOREPEAT = 0x0001, 0x0002, 0x4000
WM_HOTKEY = 0x0312
HOTKEYS = {1: (ord("J"), "toggle_mute"), 2: (ord("K"), "stop_speaking")}


def start_hotkeys(actions: dict) -> threading.Thread | None:
    """Register the hotkeys on a daemon thread; `actions` maps 'toggle_mute'/'stop_speaking' to callables."""
    if platform.system() != "Windows":
        return None

    def loop() -> None:
        user32 = ctypes.windll.user32
        for hk_id, (vk, name) in HOTKEYS.items():
            if not user32.RegisterHotKey(None, hk_id, MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, vk):
                log.warning("hotkey Ctrl+Alt+%s is taken by another program", chr(vk))
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
            if msg.message == WM_HOTKEY and msg.wParam in HOTKEYS:
                try:
                    actions[HOTKEYS[msg.wParam][1]]()
                except Exception as e:  # a hotkey must never kill the thread
                    log.error("hotkey action failed: %s", e)

    t = threading.Thread(target=loop, name="daxton-hotkeys", daemon=True)
    t.start()
    return t
