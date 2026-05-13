"""Document reading: PDF and plain-text formats."""

from __future__ import annotations

import base64
import re
import zlib
from pathlib import Path


def read_document(path: Path) -> str:
    """Return the plain-text content of a PDF or TXT file."""
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return _read_pdf(path)
    if suffix in {".txt", ".text", ".md"}:
        return path.read_text(encoding="utf-8", errors="replace")
    raise ValueError(f"Unsupported file type: {path.suffix!r}. Use PDF or TXT.")


# ---------------------------------------------------------------------------
# PDF reading — pdfplumber preferred, raw-stream fallback when unavailable
# ---------------------------------------------------------------------------

def _read_pdf(path: Path) -> str:
    try:
        import pdfplumber  # type: ignore

        with pdfplumber.open(path) as pdf:
            pages = [page.extract_text() or "" for page in pdf.pages]
        text = "\n".join(pages).strip()
        if _is_blank_acord(text):
            return ""
        return text
    except ImportError:
        return _read_pdf_raw(path)


def _is_blank_acord(text: str) -> bool:
    return "AUTOMOBILE LOSS NOTICE" in text and "ACORD 2" in text and len(text) < 6000


# ---------------------------------------------------------------------------
# Raw-stream fallback (no third-party dependencies)
# ---------------------------------------------------------------------------

def _pdf_unescape(value: str) -> str:
    replacements = {
        r"\n": "\n", r"\r": "\r", r"\t": "\t",
        r"\b": "\b", r"\f": "\f",
        r"\(": "(", r"\)": ")", r"\\": "\\",
    }
    for old, new in replacements.items():
        value = value.replace(old, new)
    return re.sub(r"\\([0-7]{1,3})", lambda m: chr(int(m.group(1), 8)), value)


def _decode_stream(raw: bytes, dictionary: bytes) -> bytes | None:
    decoded = raw.strip(b"\r\n")
    filters = re.findall(rb"/([A-Za-z0-9]+Decode)", dictionary)
    if not filters:
        return decoded
    try:
        for f in filters:
            if f == b"ASCII85Decode":
                decoded = base64.a85decode(decoded, adobe=True)
            elif f == b"FlateDecode":
                decoded = zlib.decompress(decoded)
            else:
                return None
        return decoded
    except Exception:
        return None


def _extract_literal_strings(text: str) -> list[str]:
    values: list[str] = []
    for m in re.finditer(r"\((?:\\.|[^\\)])*\)", text, re.S):
        v = _pdf_unescape(m.group(0)[1:-1]).strip()
        if v and not v.startswith("/"):
            values.append(v)
    return values


def _extract_form_values(text: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    for block in re.findall(r"<<.*?>>", text, re.S):
        name = re.search(r"/T\s*\(((?:\\.|[^\\)])*)\)", block)
        value = re.search(r"/V\s*(?:\((?:\\.|[^\\)])*\)|/[\w#]+)", block)
        if not name or not value:
            continue
        field_name = _pdf_unescape(name.group(1)).strip()
        raw = value.group(0)[2:].strip()
        if raw.startswith("("):
            field_value = _pdf_unescape(raw[1:-1]).strip()
        elif raw.startswith("/"):
            field_value = raw[1:].replace("#20", " ").strip()
        else:
            field_value = raw.strip()
        if field_name and field_value and field_value != "Off":
            fields[field_name] = field_value
    return fields


def _read_pdf_raw(path: Path) -> str:
    data = path.read_bytes()
    raw_text = data.decode("latin1", errors="replace")
    form_values = _extract_form_values(raw_text)
    chunks: list[str] = []

    for m in re.compile(
        rb"(\d+)\s+0\s+obj\s*<<(.*?)>>\s*stream\r?\n(.*?)\r?\nendstream", re.S
    ).finditer(data):
        decoded = _decode_stream(m.group(3), m.group(2))
        if decoded is None:
            continue
        stream_text = decoded.decode("latin1", errors="replace")
        form_values.update(_extract_form_values(stream_text))
        chunks.extend(_extract_literal_strings(stream_text))

    joined = "\n".join(chunks)
    if _is_blank_acord(joined) and not form_values:
        return ""

    if form_values:
        chunks.append("\n".join(f"{k}: {v}" for k, v in form_values.items()))

    seen: set[str] = set()
    unique: list[str] = []
    for chunk in chunks:
        c = _normalize(chunk)
        if c and c not in seen:
            seen.add(c)
            unique.append(c)
    return "\n".join(unique)


def _normalize(value: str) -> str:
    value = value.replace("\x00", " ")
    value = re.sub(r"[ \t]+", " ", value)
    return re.sub(r"\n{3,}", "\n\n", value).strip()
