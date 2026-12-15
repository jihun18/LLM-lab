from types import SimpleNamespace

import pytest

from core.document_ingest import DocumentIngestError, DocumentIngestor, compact_pdf_blank_lines


@pytest.mark.parametrize("text, expected", [
    ("", ""),
    ("\n \n\t\n", ""),
    ("\n제목\n\n\n본문\n\n", "제목\n\n본문"),
    ("첫 줄\r\n\r\n   \r\n다음 줄", "첫 줄\n\n다음 줄"),
    ("  항목       값   \n\n\n  크기       32g   ", "  항목       값   \n\n  크기       32g   "),
    ("왼쪽\t\t오른쪽\n\n\t\n왼쪽2\t오른쪽2", "왼쪽\t\t오른쪽\n\n왼쪽2\t오른쪽2"),
    ("첫 문단\n둘째 줄\n\n다음 문단", "첫 문단\n둘째 줄\n\n다음 문단"),
])
def test_only_empty_rows_are_compacted(text, expected):
    assert compact_pdf_blank_lines(text) == expected
    assert compact_pdf_blank_lines(expected) == expected
    assert [line for line in text.splitlines() if line.strip()] == [
        line for line in expected.splitlines() if line.strip()
    ]


def test_pdf_ingest_compacts_each_page_without_merging_pages(monkeypatch, tmp_path):
    import pypdf
    texts = ["제목\n\n\n\n항목      값\n크기      32g", "주의\n\n\n최종 사양 확인 필요"]
    pages = [SimpleNamespace(extract_text=lambda text=text, **kw: text) for text in texts]
    monkeypatch.setattr(pypdf, "PdfReader", lambda _: SimpleNamespace(is_encrypted=False, pages=pages))
    ingestor = DocumentIngestor(tmp_path)
    result = ingestor.ingest("sample.pdf", b"fake")
    content = (tmp_path / result['wiki_file']).read_text(encoding='utf-8-sig')
    assert "## PDF 1페이지\n\n제목\n\n항목      값\n크기      32g" in content
    assert "## PDF 2페이지\n\n주의\n\n최종 사양 확인 필요" in content
    assert result['pages'] == 2


def test_whitespace_only_pdf_still_requires_ocr(monkeypatch, tmp_path):
    import pypdf
    page = SimpleNamespace(extract_text=lambda **kw: "\n   \n\t\n")
    monkeypatch.setattr(pypdf, "PdfReader", lambda _: SimpleNamespace(is_encrypted=False, pages=[page]))
    with pytest.raises(DocumentIngestError, match="OCR"):
        DocumentIngestor(tmp_path).ingest("scan.pdf", b"fake")
