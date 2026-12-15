"""Preview or import PDF/TXT/MD snapshots from one explicitly chosen folder."""
import argparse
from pathlib import Path
import stat

from core.document_ingest import ALLOWED_EXTENSIONS, DocumentIngestError, DocumentIngestor


def candidates(folder: Path):
    for path in sorted(folder.iterdir()):
        entry = path.lstat()
        if (path.suffix.lower() in ALLOWED_EXTENSIONS and stat.S_ISREG(entry.st_mode)
                and not getattr(entry, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            yield path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--apply", action="store_true", help="실제로 등록합니다. 생략하면 파일 목록만 확인합니다.")
    args = parser.parse_args()
    folder = args.folder.resolve(strict=True)
    if not folder.is_dir():
        parser.error("폴더를 지정해주세요.")
    docs = DocumentIngestor(Path(__file__).resolve().parent / "wiki")
    failures = 0
    for path in candidates(folder):
        if not args.apply:
            print(f"등록 후보: {path.name}")
            continue
        try:
            with path.open("rb") as stream:
                result = docs.ingest_stream(path.name, stream)
            print(f"등록 완료: {result['original_name']}")
        except (DocumentIngestError, OSError) as error:
            failures += 1
            print(f"등록 실패: {path.name}: {error}")
    if args.apply:
        print("실행 중인 PrivAI에서 재색인하고 새로고침하세요.")
    return int(failures != 0)


if __name__ == "__main__":
    raise SystemExit(main())
