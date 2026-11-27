"""Document loading + chunking. Supports .pdf .txt .md .csv (.docx if python-docx installed)."""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from pathlib import Path

SUPPORTED = {".pdf", ".txt", ".md", ".csv", ".docx"}


@dataclass
class Document:
    name: str                 # file name, used as the citation source
    path: str
    kind: str                 # pdf | text | csv
    text: str
    rows: list[dict] = field(default_factory=list)   # csv only
    columns: list[str] = field(default_factory=list)  # csv only
    pages: int = 0


@dataclass
class Chunk:
    id: str
    source: str
    text: str


def _read_pdf(p: Path) -> tuple[str, int]:
    from pypdf import PdfReader
    r = PdfReader(str(p))
    pages = [(pg.extract_text() or "") for pg in r.pages]
    return "\n\n".join(pages), len(pages)


def _read_docx(p: Path) -> str:
    try:
        import docx  # type: ignore
    except ImportError:
        return ""
    d = docx.Document(str(p))
    return "\n\n".join(par.text for par in d.paragraphs)


def load_documents(folder: str | Path) -> list[Document]:
    folder = Path(folder)
    if not folder.is_dir():
        raise FileNotFoundError(f"documents folder not found: {folder}")
    docs: list[Document] = []
    for p in sorted(folder.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in SUPPORTED or p.name.startswith("."):
            continue
        ext = p.suffix.lower()
        name = str(p.relative_to(folder))
        if ext == ".pdf":
            text, n = _read_pdf(p)
            docs.append(Document(name, str(p), "pdf", _clean(text), pages=n))
        elif ext == ".csv":
            with p.open(newline="", encoding="utf-8-sig") as f:
                reader = csv.DictReader(f)
                rows = [dict(r) for r in reader]
                cols = reader.fieldnames or []
            text = "\n".join("; ".join(f"{k}: {v}" for k, v in r.items()) for r in rows)
            docs.append(Document(name, str(p), "csv", text, rows=rows, columns=list(cols)))
        elif ext == ".docx":
            t = _read_docx(p)
            if t:
                docs.append(Document(name, str(p), "text", _clean(t)))
        else:
            docs.append(Document(name, str(p), "text", _clean(p.read_text(encoding="utf-8", errors="ignore"))))
    return docs


def _clean(t: str) -> str:
    t = t.replace("\r", "")
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def chunk_documents(docs: list[Document], size: int = 700, overlap: int = 120) -> list[Chunk]:
    chunks: list[Chunk] = []
    for d in docs:
        if d.kind == "csv":
            # one chunk per row (rows are the natural unit), header repeated for context
            for i, r in enumerate(d.rows):
                txt = f"[{d.name} row {i + 1}] " + "; ".join(f"{k}: {v}" for k, v in r.items())
                chunks.append(Chunk(f"{d.name}#r{i + 1}", d.name, txt))
            continue
        paras = [p.strip() for p in re.split(r"\n\s*\n", d.text) if p.strip()]
        # split overly long paragraphs on sentence boundaries
        units: list[str] = []
        for p in paras:
            if len(p) <= size:
                units.append(p)
            else:
                sents = re.split(r"(?<=[.!?])\s+", p)
                buf = ""
                for s in sents:
                    if len(buf) + len(s) + 1 > size and buf:
                        units.append(buf)
                        buf = s
                    else:
                        buf = (buf + " " + s).strip()
                if buf:
                    units.append(buf)
        buf, idx = "", 0
        for u in units:
            if len(buf) + len(u) + 2 > size and buf:
                chunks.append(Chunk(f"{d.name}#{idx}", d.name, buf))
                idx += 1
                tail = buf[-overlap:] if overlap else ""
                # start overlap at a word boundary
                tail = tail[tail.find(" ") + 1:] if " " in tail else tail
                buf = (tail + "\n\n" + u).strip()
            else:
                buf = (buf + "\n\n" + u).strip()
        if buf:
            chunks.append(Chunk(f"{d.name}#{idx}", d.name, buf))
    return chunks


def inventory(docs: list[Document]) -> str:
    """Short human/LLM readable description of the folder (used by intake)."""
    lines = []
    for d in docs:
        if d.kind == "csv":
            sample = "; ".join(f"{k}={v}" for k, v in (d.rows[0].items() if d.rows else []))
            lines.append(f"- {d.name} (CSV, {len(d.rows)} rows, columns: {', '.join(d.columns)}). Example row: {sample[:300]}")
        else:
            heads = [ln.strip() for ln in d.text.splitlines() if ln.strip()][:12]
            lines.append(f"- {d.name} ({d.kind}, {len(d.text)} chars). Opening lines: " + " | ".join(heads)[:600])
    return "\n".join(lines)
