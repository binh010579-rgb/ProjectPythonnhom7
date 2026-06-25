"""
app.py
----------------------------------------------------------------------
FastAPI app cho hệ thống tìm kiếm tin tức ngữ nghĩa (semantic search).

Stack:
    - FastAPI (web framework)
    - ChromaDB (vector database, qua vector_db.py)
    - sentence-transformers/all-MiniLM-L6-v2 (embedding model, qua embedding.py)

Chạy:
    $ uvicorn app:app --reload
----------------------------------------------------------------------
"""

import os
import time
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

import vector_db

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "templates"))


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Khởi tạo dữ liệu khi server start:
    nếu ChromaDB chưa có dữ liệu thì tự động index cleaned_news.csv.
    """
    try:
        count = vector_db.get_collection_count()
        if count == 0:
            print("📦 ChromaDB rỗng, đang index dữ liệu từ cleaned_news.csv...")
            stats = vector_db.build_index()
            print(
                f"✅ Index hoàn tất: {stats['indexed']}/{stats['total_rows']} bài báo."
            )
        else:
            print(f"📚 ChromaDB đã có {count} bài báo, bỏ qua bước index ban đầu.")
    except Exception as exc:  # noqa: BLE001
        print(f"⚠️  Lỗi khi khởi tạo ChromaDB: {exc}")
    yield


app = FastAPI(
    title="Hệ thống tìm kiếm tin tức ngữ nghĩa",
    description="Semantic search tin tức với FastAPI + ChromaDB + Sentence-Transformers",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")


# ───────────────────────── TRANG CHỦ ────────────────────────────────
@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    """Render trang tìm kiếm chính."""
    try:
        sources = vector_db.get_sources()
    except Exception:  # noqa: BLE001
        sources = []
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"sources": sources},
)

# ───────────────────────── API TÌM KIẾM ─────────────────────────────
@app.get("/api/search")
async def api_search(
    q: str = Query(..., min_length=1, description="Từ khoá / câu hỏi tìm kiếm"),
    top_k: int = Query(5, ge=1, le=20, description="Số kết quả trả về"),
    nguon: Optional[str] = Query(None, description="Lọc theo nguồn báo (vd: Vnexpress)"),
):
    """Tìm kiếm ngữ nghĩa các bài báo phù hợp nhất với câu truy vấn `q`."""
    started = time.perf_counter()
    try:
        results = vector_db.search(query=q, top_k=top_k, source_filter=nguon)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Lỗi khi tìm kiếm: {exc}") from exc

    elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
    return {
        "query": q,
        "source_filter": nguon,
        "total": len(results),
        "elapsed_ms": elapsed_ms,
        "results": results,
    }


# ───────────────────────── API NGUỒN BÁO ────────────────────────────
@app.get("/api/sources")
async def api_sources():
    """Trả về danh sách các nguồn báo hiện có trong ChromaDB."""
    try:
        sources = vector_db.get_sources()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=500, detail=f"Lỗi khi lấy danh sách nguồn: {exc}"
        ) from exc
    return {"sources": sources}


# ───────────────────────── API THỐNG KÊ ─────────────────────────────
@app.get("/api/stats")
async def api_stats():
    """Trả về thống kê tổng quan của collection ChromaDB."""
    try:
        count = vector_db.get_collection_count()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Lỗi khi lấy thống kê: {exc}") from exc
    return {
        "total_documents": count,
        "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
        "collection": vector_db.COLLECTION_NAME,
    }


# ───────────────────────── API RE-INDEX ─────────────────────────────
@app.post("/api/reindex")
async def api_reindex():
    """Xoá index cũ và index lại toàn bộ cleaned_news.csv từ đầu."""
    try:
        stats = vector_db.build_index(reset=True)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Lỗi khi re-index: {exc}") from exc
    return stats


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
