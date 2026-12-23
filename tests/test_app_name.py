"""The app's name is typed in one place, "productName" in desktop/package.json; everything else reads it.
People's data must not move when it changes, so the data folder has its own fixed name."""
from pathlib import Path

from thesis_studio import config

ROOT = Path(__file__).resolve().parent.parent
SKIP_FOLDERS = {"node_modules", "dist", "data", "exports", "__pycache__"}
TEXT = {".py", ".ps1", ".bat", ".sh", ".cjs", ".mts", ".ts", ".tsx", ".js", ".css", ".html", ".json", ".sql", ".md",
        ".txt", ".toml", ".yml", ""}
# Files that cannot read a variable. CONTRIBUTING.md, "Changing the app's name", tells people to edit these by hand.
TYPED_BY_HAND = {
    "desktop/package.json",                       # the one place
    "README.md", "CONTRIBUTING.md", "DESIGN.md", "LICENSE", "pyproject.toml",
    ".github/ISSUE_TEMPLATE/bug_report.md",
    "tests/test_fresh_install.py",                # checks the data folder's fixed name
}


def _source_files():
    for path in ROOT.rglob("*"):
        rel = path.relative_to(ROOT)
        hidden = any(part.startswith(".") and part != ".github" for part in rel.parts)
        if not hidden and not SKIP_FOLDERS & set(rel.parts) and path.suffix in TEXT and path.is_file():
            yield rel.as_posix(), path


def test_the_name_is_typed_nowhere_else():
    typed = [f"{rel}:{n}" for rel, path in _source_files() if rel not in TYPED_BY_HAND
             for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
             if config.APP_NAME in line and not line.startswith(("DATA_FOLDER = ", "const DATA_FOLDER = "))]
    assert typed == []


def test_the_data_folder_does_not_follow_the_name(monkeypatch):
    before = config.user_data_dir()
    monkeypatch.setattr(config, "APP_NAME", "Another Name")
    assert config.user_data_dir() == before and before.name == config.DATA_FOLDER
    # Electron works out the same folder by itself
    main = (ROOT / "desktop" / "electron" / "main.cjs").read_text(encoding="utf-8")
    assert f'const DATA_FOLDER = "{config.DATA_FOLDER}";' in main
