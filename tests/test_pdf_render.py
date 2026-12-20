"""Tests for the PDFium-backed PDF helpers."""

from pathlib import Path

import pytest

pytest.importorskip("PIL")
pytest.importorskip("pypdfium2")

from src.common.pdf_render import (  # noqa: E402
    extract_pdf_text,
    pdf_page_count,
    render_pdf_page,
)


def _build_pdf(text: str = "Hello PDFium", pages: int = 1) -> bytes:
    """Build a minimal valid PDF without a third-party writer."""
    font_id = 3 + pages * 2
    kids = " ".join(f"{3 + index * 2} 0 R" for index in range(pages))
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {pages} >>",
    ]
    for index in range(pages):
        stream = f"BT /F1 18 Tf 20 150 Td ({text} p{index + 1}) Tj ET"
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 300] "
            f"/Contents {4 + index * 2} 0 R /Resources << /Font << /F1 {font_id} 0 R >> >> >>"
        )
        objects.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
    objects.append("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n{body}\nendobj\n".encode()
    xref_position = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode() + b"0000000000 65535 f \n"
    out += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets)
    trailer = (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_position}\n%%EOF\n"
    )
    return bytes(out + trailer.encode())


@pytest.fixture
def pdf_path(tmp_path: Path) -> Path:
    """Two-page PDF whose pages read ``Hello PDFium p1`` and ``p2``."""
    path = tmp_path / "sample.pdf"
    path.write_bytes(_build_pdf("Hello PDFium", pages=2))
    return path


class TestPdfPageCount:
    """Tests for pdf_page_count."""

    def test_counts_pages(self, pdf_path):
        """A two-page document reports two pages."""
        assert pdf_page_count(pdf_path) == 2

    def test_single_page(self, tmp_path):
        """A one-page document reports one page."""
        path = tmp_path / "one.pdf"
        path.write_bytes(_build_pdf("Solo", pages=1))
        assert pdf_page_count(path) == 1


class TestRenderPdfPage:
    """Tests for render_pdf_page."""

    def test_renders_rgb_image(self, pdf_path):
        """Rendering returns an RGB PIL image."""
        image = render_pdf_page(pdf_path, page_number=1, dpi=150)
        assert image.mode == "RGB"

    def test_scales_with_dpi(self, pdf_path):
        """A 300pt page at 144 DPI renders 600px wide."""
        image = render_pdf_page(pdf_path, page_number=1, dpi=144)
        assert image.size == (600, 600)

    def test_defaults_to_first_page(self, pdf_path):
        """The default page number is 1."""
        assert render_pdf_page(pdf_path, dpi=72).size == (300, 300)

    def test_rejects_page_below_one(self, pdf_path):
        """Page numbers are 1-indexed."""
        with pytest.raises(ValueError, match="outside 1..2"):
            render_pdf_page(pdf_path, page_number=0)

    def test_rejects_page_past_the_end(self, pdf_path):
        """A page past the end is rejected rather than silently clamped."""
        with pytest.raises(ValueError, match="outside 1..2"):
            render_pdf_page(pdf_path, page_number=3)


class TestExtractPdfText:
    """Tests for extract_pdf_text."""

    def test_extracts_every_page_with_markers(self, pdf_path):
        """Text carries the same ``[Page N]`` markers as the pdfplumber path."""
        text, page_count = extract_pdf_text(pdf_path)
        assert page_count == 2
        assert "[Page 1]" in text
        assert "[Page 2]" in text
        assert "Hello PDFium p1" in text
        assert "Hello PDFium p2" in text

    def test_page_markers_are_ordered(self, pdf_path):
        """Markers appear in page order."""
        text, _ = extract_pdf_text(pdf_path)
        assert text.index("[Page 1]") < text.index("[Page 2]")
