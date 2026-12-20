"""Dependency-policy guard.

PyMuPDF and its add-ons (pymupdf-layout, pymupdf4llm) are licensed AGPL-3.0 or
commercially by Artifex. This project ships as proprietary, so those packages must
not come back: PDF work goes through PDFium (pypdfium2) instead.
"""

import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BANNED_PREFIXES = ("pymupdf", "mupdf", "fitz")


def _package_name(requirement_line: str) -> str:
    """Return the distribution name from a requirements line."""
    return re.split(r"[=<>!~\[; ]", requirement_line.strip(), maxsplit=1)[0].lower()


def test_requirements_txt_has_no_copyleft_pdf_engine():
    """No active requirement may be PyMuPDF, MuPDF, or the fitz alias."""
    for line in (PROJECT_ROOT / "requirements.txt").read_text().splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        name = _package_name(stripped)
        assert not name.startswith(BANNED_PREFIXES), (
            f"{name} is AGPL-3.0/proprietary; use pypdfium2 instead"
        )


def test_lockfile_has_no_copyleft_pdf_engine():
    """The hash-pinned lock must not reintroduce PyMuPDF transitively."""
    lock = (PROJECT_ROOT / "requirements-lock.txt").read_text().lower()
    for name in BANNED_PREFIXES:
        assert f"\n{name}" not in lock, f"{name} is still pinned in requirements-lock.txt"


def test_source_does_not_import_fitz():
    """Source modules must not import the PyMuPDF module."""
    offenders = [
        path.relative_to(PROJECT_ROOT).as_posix()
        for path in (PROJECT_ROOT / "src").rglob("*.py")
        if re.search(r"^\s*(import fitz|from fitz)", path.read_text(), re.MULTILINE)
    ]
    assert not offenders, f"PyMuPDF still imported by: {offenders}"
