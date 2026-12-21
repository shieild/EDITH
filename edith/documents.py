"""Validate and split text within physical PDF pages. No paths from clients are opened."""

import re
import unicodedata
from dataclasses import dataclass
from hashlib import sha256
from threading import Lock

import pymupdf
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

MAX_BYTES = 10 * 1024 * 1024
MAX_FILES, MAX_PAGES, MAX_CHUNKS = 5, 100, 180
_pdf_lock = Lock()  # MuPDF cannot run concurrently on Streamlit script threads.


class UserError(Exception):
    """An actionable message safe to display."""


@dataclass(frozen=True)
class PDF:
    id: str
    name: str
    pages: int
    skipped: int
    chunks: list[Document]


def validate_name(name: str) -> None:
    if (
        not name.lower().endswith(".pdf")
        or not 4 < len(name) <= 128
        or re.search(r'[/\\:*?"<>|]', name)
        or any(unicodedata.category(c).startswith("C") for c in name)
    ):
        raise UserError("Use a plain PDF filename of up to 128 characters.")


def extract(name: str, data: bytes) -> PDF:
    validate_name(name)
    if not 0 < len(data) <= MAX_BYTES or not data.startswith(b"%PDF-"):
        raise UserError("Choose a valid, nonempty PDF up to 10 MB.")
    digest = sha256(data).hexdigest()
    pages = []
    chars = 0
    try:
        with _pdf_lock, pymupdf.open(stream=data, filetype="pdf") as doc:
            if not doc.is_pdf or doc.needs_pass:
                raise UserError("Only unlocked PDF files are supported.")
            if not 1 <= len(doc) <= MAX_PAGES:
                raise UserError(f"Use a PDF with 1–{MAX_PAGES} pages.")
            for page in doc:
                text = page.get_text("text", sort=True).replace("\x00", "").strip()
                chars += len(text)
                if chars > 200_000:
                    raise UserError("Too much text in one PDF. Split the file into smaller parts.")
                pages.append(text if any(c.isalnum() for c in text) else "")
    except UserError:
        raise
    except Exception:  # noqa: BLE001 - native PDF errors can contain user content
        raise UserError("Could not read this PDF. Try exporting a clean copy.") from None
    if not any(pages):
        raise UserError("No readable text found. Run OCR on scanned pages before uploading.")
    splitter = RecursiveCharacterTextSplitter(chunk_size=1400, chunk_overlap=180)
    chunks = []
    for number, text in enumerate(pages, start=1):
        for part in splitter.split_text(text):
            chunks.append(
                Document(
                    id=f"{digest}-{len(chunks)}",
                    page_content=part,
                    metadata={"source": name, "page": number, "file_id": digest},
                )
            )
    if len(chunks) > MAX_CHUNKS:
        raise UserError("Too many passages. Try a smaller PDF.")
    return PDF(digest, name, len(pages), pages.count(""), chunks)
