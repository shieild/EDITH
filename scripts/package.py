"""Build an allowlisted source release. Never traverse the local project tree."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
FILES = [
    "app.py",
    "README.md",
    "INTERVIEW_GUIDE.md",
    "requirements.txt",
    "requirements-dev.txt",
    ".gitignore",
    ".env.example",
    ".streamlit/config.toml",
    ".streamlit/secrets.toml.example",
    ".github/workflows/test.yml",
    "samples/Atlas.pdf",
    "samples/Beacon.pdf",
    "edith/__init__.py",
    "edith/documents.py",
    "edith/workspace.py",
    "edith/search.py",
    "edith/gemini.py",
    "edith/art.py",
    "edith/style.css",
    "scripts/generate_samples.py",
    "scripts/package.py",
    "tests/test_documents.py",
    "tests/test_live.py",
    "tests/test_pipeline.py",
    "tests/test_ui.py",
]


def build():
    for name in FILES:
        path = ROOT / name
        if not path.is_file() or path.resolve() != path:
            raise ValueError(f"Missing or linked file: {name}")
    archive = ROOT / "EDITH.zip"
    with ZipFile(archive, "w", compression=ZIP_DEFLATED) as bundle:
        for name in sorted(FILES):
            bundle.write(ROOT / name, name)
    with ZipFile(archive) as bundle:
        assert bundle.testzip() is None
        assert sorted(bundle.namelist()) == sorted(FILES)
    print(f"{archive} ({len(FILES)} files)")


if __name__ == "__main__":
    build()
