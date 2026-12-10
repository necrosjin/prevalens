"""Connects (or disconnects) the Prevalens MCP server to the Claude desktop app.

Run it with the app's own Python (the .venv that setup made):

    Windows       .venv\\Scripts\\python.exe register_mcp.py
    macOS, Linux  .venv/bin/python3 register_mcp.py

    --dry-run        show what would change, write nothing
    --remove         take the entry out again
    --config PATH    use this claude_desktop_config.json instead of finding it

It edits only the "thesis-studio" entry under mcpServers in claude_desktop_config.json. Everything else in
the file is kept, and a copy of the old file is saved first in the app's backups folder. Restart the Claude
desktop app afterwards (quit it completely, then open it).

Where Claude Desktop keeps the file:
  Windows  %APPDATA%\\Claude\\claude_desktop_config.json (or the Microsoft Store app's packaged folder)
  macOS    ~/Library/Application Support/Claude/claude_desktop_config.json
  Linux    ~/.config/Claude/claude_desktop_config.json
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

STUDIO = Path(__file__).resolve().parent
NAME = "thesis-studio"          # the connector's id; kept so existing installations keep working
PYTHON = STUDIO / ".venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python3")
ENTRY = {
    "command": str(PYTHON),
    "args": [str(STUDIO / "thesis_studio_mcp.py")],
}


def candidates() -> list[Path]:
    home = Path.home()
    if sys.platform == "win32":
        local = os.environ.get("LOCALAPPDATA", str(home / "AppData" / "Local"))
        roaming = os.environ.get("APPDATA", str(home / "AppData" / "Roaming"))
        patterns = [
            os.path.join(roaming, "Claude", "claude_desktop_config.json"),
            os.path.join(local, "Packages", "Claude_*", "LocalCache", "Roaming", "Claude", "claude_desktop_config.json"),
            os.path.join(local, "Claude-Data", "*", "claude_desktop_config.json"),
        ]
    elif sys.platform == "darwin":
        patterns = [str(home / "Library" / "Application Support" / "Claude" / "claude_desktop_config.json")]
    else:
        base = os.environ.get("XDG_CONFIG_HOME", str(home / ".config"))
        patterns = [os.path.join(base, "Claude", "claude_desktop_config.json")]
    found: list[Path] = []
    for pattern in patterns:
        found += [Path(p) for p in glob.glob(pattern)]
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", help="path to claude_desktop_config.json (found automatically if omitted)")
    parser.add_argument("--remove", action="store_true", help="remove the thesis-studio entry")
    parser.add_argument("--dry-run", action="store_true", help="show the change without writing")
    args = parser.parse_args()

    if not args.remove and not PYTHON.exists():
        print(f"The app's Python environment is missing ({PYTHON}). Run setup first.")
        return 1
    if args.config:
        path = Path(args.config)
    else:
        found = candidates()
        if not found:
            print("Could not find claude_desktop_config.json. Open Claude Desktop once (Settings > Developer > "
                  "Edit Config creates it), or pass --config with its path.")
            return 1
        if len(found) > 1:
            print("Found more than one Claude config; pass --config with the right one:")
            for p in found:
                print("  ", p)
            return 1
        path = found[0]

    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    servers = data.setdefault("mcpServers", {})
    before = servers.get(NAME)
    if args.remove:
        if before is None:
            print(f"No {NAME} entry in {path}; nothing to do.")
            return 0
        servers.pop(NAME)
        action = "Removed"
    else:
        if before == ENTRY:
            print(f"{NAME} is already registered in {path}.")
            return 0
        servers[NAME] = ENTRY
        action = "Updated" if before else "Added"

    print(f"Config: {path}")
    print(f"Other servers kept: {', '.join(k for k in servers if k != NAME) or 'none'}")
    print(f"{action} entry:")
    print(json.dumps({NAME: ENTRY if not args.remove else before}, indent=2))
    if args.dry_run:
        print("\nDry run: nothing written.")
        return 0

    sys.path.insert(0, str(STUDIO))
    from thesis_studio import config
    backups = config.BACKUP_DIR
    backups.mkdir(parents=True, exist_ok=True)
    if path.exists():
        copy = backups / f"claude_desktop_config_{datetime.now():%Y-%m-%d_%H%M%S}.json"
        shutil.copy2(path, copy)
        print(f"\nBackup of the old config: {copy}")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    print("Done. Quit the Claude desktop app completely and open it again to load the change.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
