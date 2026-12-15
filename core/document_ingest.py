from __future__ import annotations

from datetime import datetime
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import BinaryIO
import shutil
import re
import unicodedata


MAX_UPLOAD_BYTES = 100 * 1024 * 1024
UPLOAD_BLOCK_BYTES = 1024 * 1024
MAX_TEXT_BYTES = 5 * 1024 * 1024
MAX_PDF_TEXT_CHARS = 2_000_000
ALLOWED_EXTENSIONS = {".md", ".txt", ".pdf"}


def compact_pdf_blank_lines(text: str) -> str:
    """Collapse empty layout rows without changing nonempty table/column rows."""
    lines: list[str] = []
    previous_blank = True
    for line in text.splitlines():
        if not line.strip():
            if not previous_blank:
                lines.append("")
            previous_blank = True
        else:
            lines.append(line)
            previous_blank = False
    if lines and not lines[-1]:
        lines.pop()
    return "\n".join(lines)


class DocumentIngestError(ValueError):
    pass


class DocumentTooLarge(DocumentIngestError):
    pass


def upload_limit_message(limit):
    return f"파일 크기 제한: 최대 {limit // (1024 * 1024)} MiB입니다."


class DocumentIngestor:
    def __init__(self, wiki_root: Path, max_bytes: int = MAX_UPLOAD_BYTES) -> None:
        self.wiki_root = wiki_root.resolve()
        self.upload_root = self.wiki_root / "Uploads"
        self.original_root = self.wiki_root.parent / ".privai-originals" / self.wiki_root.name
        self.max_bytes = max_bytes

    def _validated_filename(self, filename: str) -> tuple[str, str, str]:
        normalized = unicodedata.normalize("NFKC", filename).strip()
        if not normalized or normalized in {".", ".."}:
            raise DocumentIngestError("파일명이 없습니다.")
        if Path(normalized).name != normalized or "/" in normalized or "\\" in normalized:
            raise DocumentIngestError("폴더 경로가 포함된 파일명은 허용되지 않습니다.")
        extension = Path(normalized).suffix.lower()
        if len(normalized) > 255 or any(char in normalized for char in ("`", ":")) or any(ord(c) < 32 for c in normalized):
            raise DocumentIngestError("너무 길거나 지원하지 않는 문자가 포함된 파일명입니다.")
        if extension not in ALLOWED_EXTENSIONS:
            raise DocumentIngestError("지원 형식은 .md, .txt, .pdf입니다.")
        stem = Path(normalized).stem
        safe_stem = re.sub(r"[^0-9A-Za-z가-힣._-]+", "-", stem).strip("-._")
        if not safe_stem:
            safe_stem = "document"
        return normalized, safe_stem[:80], extension

    def _decode_text(self, data: bytes) -> str:
        for encoding in ("utf-8-sig", "cp949"):
            try:
                return data.decode(encoding)
            except UnicodeDecodeError:
                continue
        raise DocumentIngestError("텍스트 인코딩은 UTF-8 또는 CP949여야 합니다.")

    def _extract_pdf(self, data: bytes | BinaryIO) -> tuple[str, int]:
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise DocumentIngestError(
                "PDF 처리를 위해 'python -m pip install pypdf'를 실행하세요."
            ) from exc
        try:
            reader = PdfReader(BytesIO(data) if isinstance(data, bytes) else data)
            if reader.is_encrypted and not reader.decrypt(""):
                raise DocumentIngestError("암호화된 PDF는 처리할 수 없습니다.")
            if len(reader.pages) > 100:
                raise DocumentIngestError("PDF는 최대 100페이지만 처리할 수 있습니다.")
            pages = []
            characters = 0
            for number, page in enumerate(reader.pages, start=1):
                # Preserve physical rows/column spacing instead of joining an
                # entire schedule or award table into one long sentence.
                page_text = compact_pdf_blank_lines(
                    page.extract_text(extraction_mode="layout") or ""
                ).strip()
                if page_text:
                    characters += len(page_text)
                    if characters > MAX_PDF_TEXT_CHARS:
                        raise DocumentIngestError("PDF 추출 텍스트가 너무 깁니다. 문서를 나누어 등록해주세요.")
                    pages.append(f"## PDF {number}페이지\n\n{page_text}")
        except DocumentIngestError:
            raise
        except Exception as exc:
            raise DocumentIngestError(f"PDF를 읽을 수 없습니다: {exc}") from exc
        if not pages:
            raise DocumentIngestError(
                "PDF에서 텍스트를 찾지 못했습니다. 스캔 PDF는 OCR 단계가 필요합니다."
            )
        return "\n\n".join(pages), len(reader.pages)

    def ingest(self, filename: str, data: bytes) -> dict:
        return self.ingest_stream(filename, BytesIO(data), keep_original=False)

    def ingest_stream(self, filename: str, stream: BinaryIO, *, keep_original=True) -> dict:
        original_name, safe_stem, extension = self._validated_filename(filename)
        limit = self.max_bytes if extension == ".pdf" else min(self.max_bytes, MAX_TEXT_BYTES)
        stream.seek(0, 2)
        size = stream.tell()
        if not size:
            raise DocumentIngestError("빈 파일은 업로드할 수 없습니다.")
        if size > limit:
            raise DocumentTooLarge(upload_limit_message(limit))
        stream.seek(0)

        pages = None
        if extension == ".pdf":
            extracted, pages = self._extract_pdf(stream)
        else:
            extracted = self._decode_text(stream.read()).strip()
            if not extracted:
                raise DocumentIngestError("문서에서 텍스트를 찾지 못했습니다.")

        stream.seek(0)
        digest = sha256()
        for block in iter(lambda: stream.read(UPLOAD_BLOCK_BYTES), b""):
            digest.update(block)
        checksum = digest.hexdigest()
        target_name = f"{safe_stem}-{checksum[:10]}.md"
        self.upload_root.mkdir(parents=True, exist_ok=True)
        target = (self.upload_root / target_name).resolve()
        if self.upload_root.resolve() not in target.parents:
            raise DocumentIngestError("안전하지 않은 저장 경로입니다.")

        metadata = [
            f"# {safe_stem}",
            "",
            f"> 원본 파일: `{original_name}`  ",
            f"> 가져온 시각: {datetime.now():%Y-%m-%d %H:%M:%S}  ",
            f"> 원본 형식: {extension}",
        ]
        if pages is not None:
            metadata[-1] += f" · {pages}페이지"
        content = "\n".join(metadata) + "\n\n## 문서 내용\n\n" + extracted + "\n"
        if keep_original:
            original = self.original_root / (target_name + extension)
            self.original_root.mkdir(parents=True, exist_ok=True)
            stream.seek(0)
            with NamedTemporaryFile(dir=self.original_root, delete=False) as staged:
                temporary_path = Path(staged.name)
                try:
                    shutil.copyfileobj(stream, staged, UPLOAD_BLOCK_BYTES)
                except BaseException:
                    staged.close()
                    temporary_path.unlink(missing_ok=True)
                    raise
            try:
                temporary_path.replace(original)
            finally:
                temporary_path.unlink(missing_ok=True)
        target.write_text(content, encoding="utf-8-sig")
        return {
            "original_name": original_name,
            "wiki_file": target.relative_to(self.wiki_root).as_posix(),
            "bytes": size,
            "characters": len(extracted),
            "pages": pages,
            "sha256": checksum,
        }

    def original_file(self, name: str):
        if not re.fullmatch(r"[0-9A-Za-z가-힣._-]+-[0-9a-f]{10}\.md", name):
            return None
        indexed = self.upload_root / name
        if not indexed.is_file():
            return None
        with indexed.open(encoding="utf-8-sig") as content:
            head = [content.readline(4096) for _ in range(3)]
        match = re.fullmatch(r"> 원본 파일: `([^`\r\n]+)`  \n", head[2])
        if not match:
            return None
        original_name = match[1]
        suffix = Path(original_name).suffix.lower()
        if suffix not in ALLOWED_EXTENSIONS:
            return None
        original = self.original_root / (name + suffix)
        if original.is_file() and original.resolve().parent == self.original_root.resolve():
            return original, original_name
        return None

    def list_documents(self) -> list[dict]:
        if not self.upload_root.exists():
            return []
        return [
            {
                "wiki_file": path.relative_to(self.wiki_root).as_posix(),
                "original_name": original[1] if (original := self.original_file(path.name)) else None,
                "bytes": path.stat().st_size,
                "modified_at": datetime.fromtimestamp(path.stat().st_mtime).isoformat(
                    timespec="seconds"
                ),
            }
            for path in sorted(self.upload_root.glob("*.md"))
            if path.is_file()
        ]

