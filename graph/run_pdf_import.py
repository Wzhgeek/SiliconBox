import os
from pdf_reader import read_pdf_pages
from llm_extractor import extract_entities_relations
from importer import import_extraction, close_driver


def build_document_id(file_path: str) -> str:
    base = os.path.basename(file_path)
    return os.path.splitext(base)[0]


def run_pdf_to_neo4j(file_path: str):
    document_id = build_document_id(file_path)
    pages = read_pdf_pages(file_path)

    for page in pages:
        page_num = page["page_num"]
        text = page["text"]

        extracted = extract_entities_relations(text)

        data = {
            "document_id": document_id,
            "chunk_id": f"{document_id}_page_{page_num}",
            "text": text,
            "entities": extracted.get("entities", []),
            "relations": extracted.get("relations", [])
        }

        import_extraction(data)
        print(f"第 {page_num} 页处理完成")

    close_driver()


if __name__ == "__main__":
    pdf_path = r"C:\Users\Administrator\Downloads\PDF合并.pdf"
    run_pdf_to_neo4j(pdf_path)