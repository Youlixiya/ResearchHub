"""从 PDF 字节流渲染首页缩略图（JPEG）。"""

from __future__ import annotations

import fitz


def pdf_first_page_jpeg(pdf_bytes: bytes, max_width: int = 240, jpg_quality: int = 82) -> bytes:
    if not pdf_bytes:
        raise ValueError("PDF content is empty")
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        if doc.page_count < 1:
            raise ValueError("PDF has no pages")
        page = doc[0]
        w = page.rect.width
        if w < 1:
            raise ValueError("Invalid PDF page size")
        scale = min(max_width / w, 2.0)
        mat = fitz.Matrix(scale, scale)
        pix = page.get_pixmap(matrix=mat, alpha=False)
        return pix.tobytes("jpeg", jpg_quality=jpg_quality)
    finally:
        doc.close()
