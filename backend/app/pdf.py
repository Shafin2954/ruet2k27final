"""Reading PDF files. PDFium breaks, or returns wrong text, when two threads use it at once."""

import io
from threading import Lock

import pypdfium2

MAX_PAGES = 4
_one_at_a_time = Lock()


def copyable_text(pdf: bytes) -> str:
    """The text of a PDF. A scan has none, or hardly any."""
    with _one_at_a_time, pypdfium2.PdfDocument(pdf) as document:
        pages = (page.get_textpage().get_text_range() for page in document)
        return "\n".join(pages).replace("\r", "")


def pictures_of_pages(pdf: bytes) -> list[bytes]:
    """The first pages as PNG files, so that a model can read a scan."""
    pictures = []
    with _one_at_a_time, pypdfium2.PdfDocument(pdf) as document:
        for number in range(min(len(document), MAX_PAGES)):
            picture = io.BytesIO()
            document[number].render(scale=1.5).to_pil().convert("L").save(picture, "PNG")
            pictures.append(picture.getvalue())
    return pictures
