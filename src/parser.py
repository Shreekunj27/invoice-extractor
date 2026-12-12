import io
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Optional

from PIL import Image, UnidentifiedImageError
from pypdf import PdfReader

MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB limit
MAX_TEXT_CHARS = 20_000
ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".txt"}


@dataclass
class ParsedInput:
    input_type: Literal["text", "image"]
    filename: str
    text: Optional[str] = None
    image_bytes: Optional[bytes] = None
    mime_type: Optional[str] = None


def parse_pasted_text(raw_text: str) -> ParsedInput:
    cleaned = (raw_text or "").strip()
    if not cleaned:
        raise ValueError("Invoice text is empty. Please paste invoice text or upload a file.")
    if len(cleaned) > MAX_TEXT_CHARS:
        cleaned = cleaned[:MAX_TEXT_CHARS]
    return ParsedInput(input_type="text", filename="pasted_invoice.txt", text=cleaned)


def parse_uploaded_file(filename: str, file_bytes: bytes) -> ParsedInput:
    if not file_bytes:
        raise ValueError("Uploaded file is empty.")
    if len(file_bytes) > MAX_FILE_SIZE_BYTES:
        raise ValueError(f"File exceeds the {MAX_FILE_SIZE_BYTES // (1024 * 1024)} MB safety limit.")

    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(f"Unsupported file type '{ext}'. Allowed: PDF, PNG, JPG, JPEG, TXT.")

    if ext == ".txt":
        text = file_bytes.decode("utf-8", errors="replace").strip()
        if not text:
            raise ValueError("Text file contains no readable content.")
        return ParsedInput(input_type="text", filename=filename, text=text[:MAX_TEXT_CHARS])

    if ext == ".pdf":
        reader = PdfReader(io.BytesIO(file_bytes))
        pages_text = [(page.extract_text() or "").strip() for page in reader.pages]
        full_text = "\n\n".join(p for p in pages_text if p).strip()
        if not full_text:
            raise ValueError(
                "No selectable text found in this PDF (it may be a scanned image). "
                "Upload it as PNG/JPG or paste the invoice text."
            )
        return ParsedInput(input_type="text", filename=filename, text=full_text[:MAX_TEXT_CHARS])

    # Image handling (.png, .jpg, .jpeg) — verify integrity locally before sending to LLM
    try:
        with Image.open(io.BytesIO(file_bytes)) as img:
            img.verify()
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError("Uploaded file is not a valid or readable image.") from exc

    mime_type = "image/png" if ext == ".png" else "image/jpeg"
    return ParsedInput(
        input_type="image",
        filename=filename,
        image_bytes=file_bytes,
        mime_type=mime_type,
    )