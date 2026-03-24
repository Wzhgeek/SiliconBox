import fitz  # PyMuPDF

def read_pdf_pages(file_path: str):
    doc = fitz.open(file_path)
    pages = []

    for i, page in enumerate(doc):
        text = page.get_text()
        if text and text.strip():
            pages.append({
                "page_num": i + 1,
                "text": text.strip()
            })

    return pages