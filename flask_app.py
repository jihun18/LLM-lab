import json
from pathlib import Path
from urllib.parse import unquote
from tempfile import TemporaryFile

from flask import Flask, Response, jsonify, request, send_file

from core.config import settings
from core.document_ingest import (DocumentIngestError, DocumentIngestor, DocumentTooLarge,
                                 UPLOAD_BLOCK_BYTES, upload_limit_message)
from core.search import SearchKnowledge, SEARCH_MODES
from core.model_modes import build_model_modes
from core.ollama_client import OllamaClient, OllamaError
from core.rag_service import rag_response, rag_stream_events
from core.document_scope import DocumentScopeError, validate_document_scope


app = Flask(__name__)
client = OllamaClient()
ROOT = Path(__file__).resolve().parent
knowledge = SearchKnowledge(ROOT / "wiki", client, settings.embedding_model, settings.semantic_threshold)
knowledge.reindex()
documents = DocumentIngestor(ROOT / "wiki")


@app.get("/")
def home():
    response = send_file(ROOT / "privAI.html")
    response.headers["Cache-Control"] = "no-store, max-age=0"
    response.headers["Pragma"] = "no-cache"
    return response


@app.get("/health")
def health():
    try:
        return jsonify(**client.health(), framework="Flask")
    except Exception as exc:
        return jsonify(error=str(exc)), 503


@app.get("/models")
def models():
    try:
        installed = client.list_models()
        return jsonify(
            models=installed,
            modes=build_model_modes(installed),
            default=settings.default_model,
        )
    except OllamaError as exc:
        return jsonify(error=str(exc)), 503


@app.get("/knowledge/status")
def knowledge_status():
    return jsonify(knowledge.status())


@app.post("/knowledge/reindex")
def knowledge_reindex():
    return jsonify(knowledge.reindex())


@app.get("/documents")
def document_list():
    return jsonify(documents=documents.list_documents(), max_upload_bytes=documents.max_bytes)


@app.get("/documents/original/<name>")
def document_original(name):
    original = documents.original_file(name)
    if not original:
        return jsonify(detail="보관된 원본이 없습니다."), 404
    path, filename = original
    response = send_file(path, as_attachment=True, download_name=filename, mimetype="application/octet-stream")
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.post("/documents/upload")
def document_upload():
    filename = unquote(request.headers.get("x-filename", ""))
    content_length = request.content_length
    if content_length and content_length > documents.max_bytes:
        return jsonify(detail=upload_limit_message(documents.max_bytes)), 413
    try:
        with TemporaryFile() as staged:
            size = 0
            for block in iter(lambda: request.stream.read(UPLOAD_BLOCK_BYTES), b""):
                size += len(block)
                if size > documents.max_bytes:
                    raise DocumentTooLarge(upload_limit_message(documents.max_bytes))
                staged.write(block)
            document = documents.ingest_stream(filename, staged)
    except DocumentTooLarge as exc:
        return jsonify(detail=str(exc)), 413
    except DocumentIngestError as exc:
        return jsonify(detail=str(exc)), 400
    return jsonify(document=document, knowledge=knowledge.reindex())


def validated_chat_data():
    data = request.get_json(silent=True) or {}
    prompt = str(data.get("prompt", "")).strip()
    if not prompt:
        return None, (jsonify(error="prompt는 필수입니다."), 400)
    return {
        "prompt": prompt,
        "model": data.get("model") or settings.default_model,
        "system": data.get("system"),
    }, None


def validated_rag_data():
    data, error = validated_chat_data()
    if error:
        return None, error
    data["search_mode"] = (request.get_json(silent=True) or {}).get("search_mode", "bm25")
    if data["search_mode"] not in SEARCH_MODES:
        return None, (jsonify(error="지원하지 않는 검색 방식입니다."), 400)
    raw_top_k = (request.get_json(silent=True) or {}).get("top_k", 3)
    try:
        data["top_k"] = min(max(int(raw_top_k), 1), 5)
    except (TypeError, ValueError):
        return None, (jsonify(error="top_k는 1부터 5까지의 정수여야 합니다."), 400)
    data["source"] = (request.get_json(silent=True) or {}).get("source")
    try:
        validate_document_scope(knowledge, data["source"])
    except DocumentScopeError as exc:
        return None, (jsonify(error=str(exc)), 400)
    return data, None


@app.post("/chat")
def chat():
    data, error = validated_chat_data()
    if error:
        return error
    try:
        return jsonify(client.chat(**data))
    except OllamaError as exc:
        return jsonify(error=str(exc)), 502


@app.post("/chat/stream")
def chat_stream():
    data, error = validated_chat_data()
    if error:
        return error

    def generate():
        try:
            for chunk in client.stream_chat(**data):
                yield json.dumps(chunk, ensure_ascii=False) + "\n"
        except OllamaError as exc:
            yield json.dumps({"error": str(exc)}, ensure_ascii=False) + "\n"

    return Response(generate(), mimetype="application/x-ndjson")


@app.post("/rag/chat")
def rag_chat():
    data, error = validated_rag_data()
    if error:
        return error
    try:
        return jsonify(rag_response(**data, knowledge=knowledge, client=client))
    except DocumentScopeError as exc:
        return jsonify(error=str(exc)), 400
    except OllamaError as exc:
        return jsonify(error=str(exc)), 502


@app.post("/rag/chat/stream")
def rag_chat_stream():
    data, error = validated_rag_data()
    if error:
        return error

    def generate():
        try:
            for event in rag_stream_events(**data, knowledge=knowledge, client=client):
                yield json.dumps(event, ensure_ascii=False) + "\n"
        except (OllamaError, DocumentScopeError) as exc:
            yield json.dumps({"error": str(exc)}, ensure_ascii=False) + "\n"

    return Response(generate(), mimetype="application/x-ndjson")


@app.post("/summarize")
def summarize():
    data = request.get_json(silent=True) or {}
    text = str(data.get("text", "")).strip()
    if not text:
        return jsonify(error="text는 필수입니다."), 400
    sentences = min(max(int(data.get("max_sentences", 3)), 1), 10)
    prompt = f"다음 글을 {sentences}문장 이내의 한국어로 요약하고 요약문만 출력하세요.\n\n{text}"
    try:
        return jsonify(client.chat(prompt, data.get("model")))
    except OllamaError as exc:
        return jsonify(error=str(exc)), 502


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
