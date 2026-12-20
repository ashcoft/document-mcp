"""PDF page rendering and text extraction backed by PDFium.

PDFium is reached through pypdfium2 (Apache-2.0 / BSD-3-Clause), which keeps the
dependency graph free of copyleft PDF engines. Every helper opens and closes its
own document handle, so callers never manage native resources.
"""

import logging
from pathlib import Path

from PIL import Image

logger = logging.getLogger(__name__)

PDF_POINTS_PER_INCH = 72


def _open_document(file_path: Path):
    """Open a PDF with pypdfium2.

    Raises:
        ImportError: pypdfium2 is not installed.
        PdfiumError: the file is not a readable PDF.
    """
    import pypdfium2 as pdfium

    return pdfium.PdfDocument(str(file_path))


def pdf_page_count(file_path: Path) -> int:
    """Return the number of pages in a PDF."""
    document = _open_document(file_path)
    try:
        return len(document)
    finally:
        document.close()


def render_pdf_page(file_path: Path, page_number: int = 1, dpi: int = 300) -> Image.Image:
    """Render one PDF page to a PIL image at the requested resolution.

    Args:
        file_path: Path to the PDF.
        page_number: Page to render, 1-indexed.
        dpi: Resolution for rendering; PDF user space is 72 DPI.

    Returns:
        RGB PIL image of the page.

    Raises:
        ValueError: page_number is outside the document.
        ImportError: pypdfium2 is not installed.
    """
    document = _open_document(file_path)
    try:
        if page_number < 1 or page_number > len(document):
            raise ValueError(f"page {page_number} is outside 1..{len(document)}")
        page = document[page_number - 1]
        bitmap = page.render(scale=dpi / PDF_POINTS_PER_INCH)
        try:
            return bitmap.to_pil().copy()
        finally:
            close = getattr(bitmap, "close", None)
            if close is not None:
                close()
    finally:
        document.close()


def extract_pdf_text(file_path: Path) -> tuple[str, int]:
    """Extract native text from every page of a PDF.

    Args:
        file_path: Path to the PDF.

    Returns:
        Tuple of (text with ``[Page N]`` markers, page count). Pages without
        extractable text are skipped, matching the pdfplumber path.
    """
    document = _open_document(file_path)
    try:
        page_count = len(document)
        text_parts = []
        for index in range(page_count):
            text = document[index].get_textpage().get_text_range()
            if text.strip():
                text_parts.append(f"\n[Page {index + 1}]\n{text}")
        return "\n".join(text_parts), page_count
    finally:
        document.close()
