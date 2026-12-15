from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import app
import flask_app
from core.document_ingest import DocumentIngestor, MAX_UPLOAD_BYTES
from import_documents import candidates


@pytest.mark.parametrize("module", [app, flask_app])
def test_upload_can_recover_exact_original_with_filename(module, tmp_path, monkeypatch):
    docs = DocumentIngestor(tmp_path / "wiki")
    monkeypatch.setattr(module, "documents", docs)
    monkeypatch.setattr(module, "knowledge", SimpleNamespace(reindex=lambda: {}))
    client = TestClient(app.app) if module is app else flask_app.app.test_client()
    content = b"Source paragraph"
    kwargs = {"content": content} if module is app else {"data": content}
    result = client.post("/documents/upload", headers={"X-Filename": "original.txt"}, **kwargs)
    assert result.status_code == 200
    payload = result.json() if module is app else result.get_json()
    name = payload["document"]["wiki_file"].split("/")[-1]
    downloaded = client.get("/documents/original/" + name)
    assert downloaded.status_code == 200
    assert (downloaded.content if module is app else downloaded.data) == content
    assert "attachment" in downloaded.headers["Content-Disposition"]
    assert "original.txt" in downloaded.headers["Content-Disposition"]
    downloaded.close()
    assert client.get("/documents/original/unlisted.md").status_code == 404


@pytest.mark.parametrize("module", [app, flask_app])
def test_oversized_upload_is_not_indexed(module, tmp_path, monkeypatch):
    docs = DocumentIngestor(tmp_path / "wiki", max_bytes=16)
    monkeypatch.setattr(module, "documents", docs)
    client = TestClient(app.app) if module is app else flask_app.app.test_client()
    kwargs = {"content": b"a" * 17} if module is app else {"data": b"a" * 17}
    assert client.post("/documents/upload", headers={"X-Filename": "large.pdf"}, **kwargs).status_code == 413
    assert docs.list_documents() == []
    assert not docs.original_root.exists()


def test_fastapi_checks_stream_without_content_length(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "documents", DocumentIngestor(tmp_path / "wiki", max_bytes=16))
    with TestClient(app.app) as client:
        response = client.post("/documents/upload", headers={"X-Filename": "large.pdf"},
                               content=iter([b"a" * 12, b"b" * 12]))
    assert response.status_code == 413


def test_pdf_larger_than_old_limit_is_streamed_and_retained(tmp_path, monkeypatch):
    docs = DocumentIngestor(tmp_path / "wiki")
    data = b"x" * (6 * 1024 * 1024)

    def fake_extract(stream):
        assert not isinstance(stream, bytes)
        return "PDF 근거", 1

    monkeypatch.setattr(docs, "_extract_pdf", fake_extract)
    result = docs.ingest_stream("larger.pdf", BytesIO(data))
    path, name = docs.original_file(Path(result["wiki_file"]).name)
    assert path.read_bytes() == data and name == "larger.pdf"
    assert MAX_UPLOAD_BYTES == 100 * 1024 * 1024


def test_folder_candidates_are_limited_to_selected_top_level(tmp_path):
    (tmp_path / "doc.pdf").touch()
    (tmp_path / "ignored.exe").touch()
    nested = tmp_path / "nested"
    nested.mkdir()
    (nested / "nested.txt").touch()
    assert [p.name for p in candidates(tmp_path)] == ["doc.pdf"]
