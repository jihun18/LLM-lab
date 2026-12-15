import json
from pathlib import Path
from urllib.parse import unquote
from tempfile import TemporaryFile
from starlette.concurrency import run_in_threadpool

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse

from core.config import settings
from core.document_ingest import DocumentIngestError, DocumentIngestor, DocumentTooLarge, upload_limit_message
from core.search import SearchKnowledge
from core.model_modes import build_model_modes
from core.ollama_client import OllamaClient, OllamaError
from core.rag_service import rag_response, rag_stream_events
from core.schemas import ChatRequest, RagRequest, SummarizeRequest
from core.document_scope import DocumentScopeError, validate_document_scope


app = FastAPI(
    title="privAI Local LLM API",
    description="Ollama 기반 저사양 PC용 로컬 LLM REST API",
    version="0.1.0",
)
client = OllamaClient()
ROOT = Path(__file__).resolve().parent
knowledge = SearchKnowledge(ROOT / "wiki", client, settings.embedding_model, settings.semantic_threshold)
knowledge.reindex()
documents = DocumentIngestor(ROOT / "wiki")


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(
        ROOT / "privAI.html",
        headers={
            "Cache-Control": "no-store, max-age=0",
            "Pragma": "no-cache",
        },
    )


@app.get("/health")
def health() -> dict:
    try:
        return {**client.health(), "framework": "FastAPI"}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/models")
def models() -> dict:
    try:
        installed = client.list_models()
        return {
            "models": installed,
            "modes": build_model_modes(installed),
            "default": settings.default_model,
        }
    except OllamaError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/chat")
def chat(request: ChatRequest) -> dict:
    try:
        return client.chat(request.prompt, request.model, request.system)
    except OllamaError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/chat/stream")
def chat_stream(request: ChatRequest) -> StreamingResponse:
    def generate():
        try:
            for chunk in client.stream_chat(request.prompt, request.model, request.system):
                yield json.dumps(chunk, ensure_ascii=False) + "\n"
        except OllamaError as exc:
            yield json.dumps({"error": str(exc)}, ensure_ascii=False) + "\n"

    return StreamingResponse(generate(), media_type="application/x-ndjson")


@app.get("/knowledge/status")
def knowledge_status() -> dict:
    return knowledge.status()


@app.post("/knowledge/reindex")
def knowledge_reindex() -> dict:
    return knowledge.reindex()


@app.get("/documents")
def document_list() -> dict:
    return {"documents": documents.list_documents(), "max_upload_bytes": documents.max_bytes}


@app.get("/documents/original/{name}")
def document_original(name: str):
    original = documents.original_file(name)
    if not original:
        raise HTTPException(status_code=404, detail="보관된 원본이 없습니다.")
    path, filename = original
    return FileResponse(path, filename=filename, media_type="application/octet-stream",
                        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


@app.post("/documents/upload")
async def document_upload(request: Request) -> dict:
    encoded_filename = request.headers.get("x-filename", "")
    filename = unquote(encoded_filename)
    content_length = request.headers.get("content-length")
    if content_length and not (content_length.isascii() and content_length.isdecimal() and len(content_length) <= 20):
        raise HTTPException(status_code=400, detail="잘못된 파일 크기입니다.")
    if content_length and int(content_length) > documents.max_bytes:
        raise HTTPException(status_code=413, detail=upload_limit_message(documents.max_bytes))
    try:
        with TemporaryFile() as staged:
            size = 0
            async for block in request.stream():
                size += len(block)
                if size > documents.max_bytes:
                    raise DocumentTooLarge(upload_limit_message(documents.max_bytes))
                await run_in_threadpool(staged.write, block)
            document = await run_in_threadpool(documents.ingest_stream, filename, staged)
    except DocumentTooLarge as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except DocumentIngestError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"document": document, "knowledge": await run_in_threadpool(knowledge.reindex)}


@app.post("/rag/chat")
def rag_chat(request: RagRequest) -> dict:
    try:
        validate_document_scope(knowledge, request.source)
        return rag_response(
            request.prompt,
            request.model,
            request.system,
            request.top_k,
            knowledge,
            client,
            request.search_mode,
            request.source,
        )
    except DocumentScopeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except OllamaError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/rag/chat/stream")
def rag_chat_stream(request: RagRequest) -> StreamingResponse:
    try:
        validate_document_scope(knowledge, request.source)
    except DocumentScopeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    def generate():
        try:
            for event in rag_stream_events(
                request.prompt,
                request.model,
                request.system,
                request.top_k,
                knowledge,
                client,
                request.search_mode,
                request.source,
            ):
                yield json.dumps(event, ensure_ascii=False) + "\n"
        except (OllamaError, DocumentScopeError) as exc:
            yield json.dumps({"error": str(exc)}, ensure_ascii=False) + "\n"

    return StreamingResponse(generate(), media_type="application/x-ndjson")


@app.post("/summarize")
def summarize(request: SummarizeRequest) -> dict:
    prompt = (
        f"다음 글을 핵심 사실을 유지하면서 {request.max_sentences}문장 이내의 한국어로 "
        f"요약하세요. 요약문만 출력하세요.\n\n{request.text}"
    )
    try:
        return client.chat(prompt, request.model)
    except OllamaError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
