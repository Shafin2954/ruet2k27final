"""PDFs are read one at a time: PDFium gives wrong text when threads share it."""

from concurrent.futures import ThreadPoolExecutor

from app.pdf import copyable_text, pictures_of_pages


def simple_pdf(text: str) -> bytes:
    """One page with one line of text."""
    drawing = f"BT /F1 12 Tf 20 100 Td ({text}) Tj ET".encode()
    return b"""%%PDF-1.4
1 0 obj <</Type/Catalog/Pages 2 0 R>> endobj
2 0 obj <</Type/Pages/Kids[3 0 R]/Count 1>> endobj
3 0 obj <</Type/Page/Parent 2 0 R/MediaBox[0 0 600 200]/Contents 4 0 R
/Resources<</Font<</F1 5 0 R>>>>>> endobj
4 0 obj <</Length %d>> stream
%s
endstream endobj
5 0 obj <</Type/Font/Subtype/Type1/BaseFont/Helvetica>> endobj
trailer <</Root 1 0 R>>
%%%%EOF""" % (len(drawing), drawing)


def test_many_threads_get_the_right_text():
    texts = [f"Document number {number}" for number in range(300)]
    with ThreadPoolExecutor(12) as threads:
        assert list(threads.map(copyable_text, map(simple_pdf, texts))) == texts


def test_pages_become_pictures():
    (picture,) = pictures_of_pages(simple_pdf("Hello"))
    assert picture.startswith(b"\x89PNG")
