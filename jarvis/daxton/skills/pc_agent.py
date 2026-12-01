"""Hand a multi-step GUI task to Windows-Use (UI Automation agent): clicks, typing, windows, PowerShell."""

from __future__ import annotations

import os
import platform
from typing import Annotated

from .context import SkillContext
from .registry import skill


def _make_llm():
    """PC_AGENT_PROVIDER = gemini | ollama. Keys come from the environment (.env)."""
    provider = os.environ.get("PC_AGENT_PROVIDER", "gemini").lower()
    if provider == "ollama":
        from windows_use.providers.ollama import ChatOllama
        return ChatOllama(model=os.environ.get("PC_AGENT_MODEL", "qwen3:8b"))
    from windows_use.providers.google import ChatGoogle
    return ChatGoogle(model=os.environ.get("PC_AGENT_MODEL", "gemini-2.5-flash"))


@skill()
def control_pc(task: Annotated[str, "What to do on the computer, in plain words, e.g. 'open Notepad and write a shopping list'."],
               ctx: SkillContext = None) -> str:
    """Do a multi-step task on the Windows desktop by clicking, typing and running commands. Use for anything open_app cannot do alone."""
    if platform.system() != "Windows":
        return "control_pc only works on Windows."
    try:
        from windows_use import Agent
    except ImportError:
        return "Windows-Use is not installed."
    try:
        result = Agent(llm=_make_llm(), use_vision=False, max_steps=int(os.environ.get("PC_AGENT_MAX_STEPS", "15")),
                       log_to_console=False).invoke(task=task)
    except Exception as e:
        return f"The PC agent failed: {e}"
    return (getattr(result, "content", None) or str(result))[:500]
