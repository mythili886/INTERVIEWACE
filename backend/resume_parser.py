import pymupdf


MAX_CONTEXT_CHARS = 4000


def extract_text_from_upload(file_bytes: bytes, filename: str = "") -> str:
    """Extract clean plain text from an uploaded PDF or TXT file."""
    if not file_bytes:
        raise ValueError("Uploaded file is empty.")

    lower_name = (filename or "").lower()
    if lower_name.endswith(".pdf"):
        try:
            doc = pymupdf.open(stream=file_bytes, filetype="pdf")
            pages = [page.get_text("text") for page in doc]
            doc.close()
            text = "\n".join(pages).strip()
        except Exception as error:
            raise ValueError(f"Could not read PDF file: {error}") from error
    else:
        try:
            text = file_bytes.decode("utf-8", errors="replace").strip()
        except Exception as error:
            raise ValueError(f"Could not read text file: {error}") from error

    lines = [line.strip() for line in text.splitlines() if line.strip()]
    cleaned = "\n".join(lines)
    if not cleaned:
        raise ValueError("No readable text was found in the uploaded file.")

    return cleaned[:MAX_CONTEXT_CHARS]
