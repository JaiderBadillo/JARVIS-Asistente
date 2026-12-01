"""Ask Codex (OpenAI's coding agent, installed with the Codex desktop app) a hard question or a coding job."""

from __future__ import annotations

import glob
import os
import shutil
import subprocess
import tempfile
from typing import Annotated

from .context import SkillContext
from .registry import skill


def _find_codex() -> str | None:
    found = os.environ.get("CODEX_BIN") or shutil.which("codex")
    if found:
        return found
    pattern = os.path.join(os.environ.get("LOCALAPPDATA", ""), "OpenAI", "Codex", "bin", "*", "codex.exe")
    return max(glob.glob(pattern), key=os.path.getmtime, default=None)


@skill()
def ask_codex(question: Annotated[str, "The question or job for Codex, in plain words."], ctx: SkillContext = None) -> str:
    """Ask Codex, a stronger AI, for hard questions, explanations, code or analysis. Slow (10-60 s): use when your own answer is not enough."""
    exe = _find_codex()
    if not exe:
        return "Codex is not installed on this computer."
    with tempfile.TemporaryDirectory(prefix="jarvis-codex-") as tmp:
        out = os.path.join(tmp, "answer.txt")
        # read-only sandbox in an empty temp folder: Codex can think and answer but cannot change the user's files
        cmd = [exe, "exec", "--skip-git-repo-check", "--sandbox", "read-only", "--ephemeral", "-o", out,
               "Responde en español, breve y claro, apto para leerse en voz alta. " + question]
        try:
            subprocess.run(cmd, cwd=tmp, capture_output=True, stdin=subprocess.DEVNULL, timeout=int(os.environ.get("CODEX_TIMEOUT", "120")))
            answer = open(out, encoding="utf-8").read().strip()
        except subprocess.TimeoutExpired:
            return "Codex took too long to answer."
        except OSError:
            return "Codex did not return an answer; it may need you to sign in to the Codex app."
    return answer[:1200] or "Codex returned an empty answer."


# --- development jobs: Codex may WRITE, but only inside one projects folder -----------------------------------------
import threading
from datetime import datetime
from pathlib import Path

from .work import _book, _slug  # the task list `task_status` already reads

PROJECTS = Path(os.environ.get("CODEX_PROJECTS_DIR") or Path(__file__).resolve().parents[3] / "proyectos")


def _run_codex_job(task: dict, ctx: SkillContext, exe: str, timeout: float) -> None:
    out = Path(task["folder"]) / ".codex_answer.txt"
    # workspace-write sandbox: writes only under the task folder (and no network by default)
    cmd = [exe, "exec", "--skip-git-repo-check", "--sandbox", "workspace-write", "-o", str(out), task["task"]]
    try:
        r = subprocess.run(cmd, cwd=task["folder"], capture_output=True, stdin=subprocess.DEVNULL, timeout=timeout)
        task["status"] = "done" if r.returncode == 0 else "failed"
        task["result"] = out.read_text(encoding="utf-8").strip() if out.exists() else r.stderr.decode("utf-8", "replace")[-800:]
    except subprocess.TimeoutExpired:
        task["status"], task["result"] = "timed out", "stopped after the time limit"
    except Exception as e:
        task["status"], task["result"] = "failed", str(e)
    task["finished"] = datetime.now().isoformat(timespec="seconds")
    summary = (task["result"].strip().splitlines() or ["sin resumen"])[0][:220]
    ctx.notify(f"Codex task {task['id']} {task['status']}: {summary}")


@skill()
def codex_develop(task: Annotated[str, "What to build, in detail: language, features, behaviour."],
                  ctx: SkillContext = None) -> str:
    """Have Codex write software for the user, in the background, inside the projects folder. Use when asked to start a development, an app, a script or a website."""
    exe = _find_codex()
    if not exe:
        return "Codex is not installed on this computer."
    task = (task or "").strip()
    if len(task) < 8:
        return "Error: tell me what to build."
    folder = PROJECTS / f"{datetime.now():%Y%m%d-%H%M}-{_slug(task)}"
    folder.mkdir(parents=True, exist_ok=True)
    record = {"id": f"T{len(_book.tasks) + 1}", "task": task, "folder": str(folder), "status": "running",
              "started": datetime.now().isoformat(timespec="seconds")}
    _book.add(record)
    threading.Thread(target=_run_codex_job, args=(record, ctx, exe, 1200.0), name=f"codex-{record['id']}", daemon=True).start()
    return f"Started {record['id']}: Codex is building it in the folder {folder.name}. I'll tell you when it's done."
