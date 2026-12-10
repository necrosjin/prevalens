"""Launcher the Claude desktop app runs:  .venv\\Scripts\\python.exe thesis_studio_mcp.py

It only makes the thesis_studio package importable from wherever Claude starts it, then runs the
MCP server over stdio.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from thesis_studio.mcp_server import main  # noqa: E402

main()
