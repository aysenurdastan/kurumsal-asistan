"""Doküman okuma ve başlık/paragraf bazlı akıllı parçalama."""
import io
import re
from pypdf import PdfReader
from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph

MAX_PDF_PAGES = 300


def _decode_text(raw: bytes) -> str:
    for enc in ("utf-8-sig", "cp1254"):   # cp1254: Türkçe Windows dosyaları
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="ignore")


def _docx_to_text(raw_bytes: bytes) -> str:
    """DOCX'i sırasıyla okur: başlıklar '# ' olur, tablolar satır satır korunur."""
    doc = Document(io.BytesIO(raw_bytes))
    blocks: list[str] = []
    for child in doc.element.body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            para = Paragraph(child, doc)
            text = para.text.strip()
            if not text:
                continue
            style = (para.style.name or "") if para.style is not None else ""
            if style.lower().startswith(("heading", "başlık", "title")):
                blocks.append(f"# {text}")
            else:
                blocks.append(text)
        elif tag == "tbl":
            table = Table(child, doc)
            rows = []
            for row in table.rows:
                cells, prev = [], None
                for cell in row.cells:
                    ct = cell.text.strip().replace("\n", " ")
                    if ct and ct != prev:        # birleştirilmiş hücre tekrarını ele
                        cells.append(ct)
                    prev = ct
                if cells:
                    rows.append(" | ".join(cells))
            if rows:
                blocks.append("\n".join(rows))
    return "\n\n".join(blocks)


def extract_text_from_doc_bytes(filename: str, raw_bytes: bytes) -> tuple[str, str]:
    """PDF, DOCX, TXT ve MD dosyalarından metin çıkarır. Dönüş: (metin, uyarı_mesajı)."""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    try:
        if ext in ("txt", "md"):
            return _decode_text(raw_bytes), ""

        if ext == "docx":
            text = _docx_to_text(raw_bytes)
            if not text.strip():
                return "", "DOCX dosyasında okunabilir metin bulunamadı."
            return text, ""

        if ext == "pdf":
            reader = PdfReader(io.BytesIO(raw_bytes))
            if reader.is_encrypted:
                return "", "PDF parola korumalı; lütfen korumasız bir kopya yükleyin."
            pages, warn = [], ""
            for i, page in enumerate(reader.pages):
                if i >= MAX_PDF_PAGES:
                    warn = f"PDF çok uzun; yalnızca ilk {MAX_PDF_PAGES} sayfa işlendi."
                    break
                txt = page.extract_text()
                if txt and txt.strip():
                    pages.append(txt.strip())
            text = "\n\n".join(pages)
            if not text.strip():
                return "", ("Bu PDF taranmış (görsel tabanlı) görünüyor; metin katmanı bulunamadı. "
                            "Lütfen OCR uygulanmış PDF veya DOCX/TXT yükleyin.")
            return text, warn
    except Exception:
        return "", "Dosya okunamadı veya bozuk. Lütfen dosyayı kontrol edip tekrar deneyin."
    return "", "Desteklenmeyen dosya biçimi."


def _hard_split(text: str, max_chars: int) -> list[str]:
    """Noktalama içermeyen aşırı uzun satırları kelime sınırından böler."""
    out, cur = [], ""
    for word in text.split():
        if cur and len(cur) + len(word) + 1 > max_chars:
            out.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}".strip()
    if cur:
        out.append(cur)
    return out


def smart_chunk_document(raw_text: str, max_chars: int = 850, overlap_sentences: int = 1) -> list[str]:
    """Başlık bazlı bölümlere ayırır; uzun bölümleri cümle sınırından, örtüşmeli ve başlığı tekrarlayarak böler."""
    if not raw_text or not raw_text.strip():
        return []

    sections = re.split(r"(?m)^(?=#{1,6}\s)", raw_text.strip())
    chunks: list[str] = []

    for sec in sections:
        sec = sec.strip()
        if not sec:
            continue
        first_line = sec.splitlines()[0].strip()
        header = first_line if first_line.startswith("#") else ""

        if len(sec) <= max_chars:
            chunks.append(sec)
            continue

        sentences: list[str] = []
        for s in re.split(r"(?<=[.!?])\s+", sec):
            if len(s) > max_chars:
                sentences.extend(_hard_split(s, max_chars))
            elif s.strip():
                sentences.append(s.strip())

        current: list[str] = []
        current_len = 0
        for sent in sentences:
            if current_len + len(sent) > max_chars and current:
                block = " ".join(current).strip()
                if header and not block.startswith(header):
                    block = f"{header}\n{block}"
                chunks.append(block)
                current = current[-overlap_sentences:] if overlap_sentences > 0 else []
                current_len = sum(len(x) + 1 for x in current)
            current.append(sent)
            current_len += len(sent) + 1

        if current:
            block = " ".join(current).strip()
            if header and not block.startswith(header):
                block = f"{header}\n{block}"
            chunks.append(block)

    return [c for c in chunks if len(c.strip()) >= 15]
