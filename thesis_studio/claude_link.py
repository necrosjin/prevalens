"""Connect the Claude desktop app in one click: runs register_mcp.py, the script the README names, and returns what it says."""
from __future__ import annotations

import os
import subprocess
import sys

from . import config
from .services.common import RuleViolation

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def connect() -> str:
    command = [sys.executable, str(config.STUDIO_DIR / "register_mcp.py")]
    if os.environ.get("PREVALENS_CLAUDE_CONFIG"):                    # another config file, for tests and practice runs
        command += ["--config", os.environ["PREVALENS_CLAUDE_CONFIG"]]
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=60, cwd=config.STUDIO_DIR,
                              stdin=subprocess.DEVNULL, creationflags=_NO_WINDOW)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise RuleViolation(f"Could not run the connect script: {e}") from None
    said = (done.stdout + done.stderr).strip()
    if done.returncode:
        raise RuleViolation(said or "Could not connect the Claude desktop app.")
    return said.splitlines()[-1] if said else "Done."
