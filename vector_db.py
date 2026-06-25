"""
vector_db.py
----------------------------------------------------------------------
Module quản lý cơ sở dữ liệu vector (ChromaDB) cho hệ thống tìm kiếm tin
tức ngữ nghĩa.

Chức năng chính:
    - Đọc dữ liệu từ cleaned_news.csv
    - Sinh embedding (qua embedding.py) và nạp vào ChromaDB (build_index)
    - Tìm kiếm ngữ nghĩa theo câu truy vấn (search)
    - Lấy danh sách nguồn báo / thống kê số lượng bài đã index

Chạy trực tiếp file này (python vector_db.py) để index dữ liệu:
    $ python vector_db.py
----------------------------------------------------------------------
"""

import hashlib
import os
from typing import Any, Dict, List, Optional

import chromadb
import pandas as pd
from chromadb import Documents, EmbeddingFunction, Embeddings

from embedding import build_document_text, clean_text, embed_texts

# ───────────────────────── CẤU HÌNH CHUNG ──────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_PATH = os.path.join(BASE_DIR, "cleaned_news.csv")
CHROMA_DIR = os.path.join(BASE_DIR, "chroma_db")

COLLECTION_NAME = "news_articles"

# Các cột bắt buộc cần có trong cleaned_news.csv
REQUIRED_COLUMNS = [
    "nguon",
    "tieu_de",
    "ngay_dang",
    "tac_gia",
    "noi_dung",
    "so_binh_luan",
    "link",
]

# Số ký tự trích đoạn nội dung hiển thị trong kết quả tìm kiếm
PREVIEW_CHARS = 300

# Singletons
_client: Optional[chromadb.ClientAPI] = None
_collection = None


# ───────────────────────── EMBEDDING FUNCTION ──────────────────────
class SentenceTransformerEmbeddingFunction(EmbeddingFunction):
    """
    Embedding function tuỳ biến cho ChromaDB, sử dụng mô hình
    sentence-transformers/all-MiniLM-L6-v2 thông qua embedding.py.

    Khi được gán cho collection, ChromaDB sẽ tự gọi __call__ mỗi khi
    add/upsert/query bằng documents/query_texts, không cần tự tay
    sinh embedding ở nơi gọi.
    """

    def __call__(self, input: Documents) -> Embeddings:  # noqa: A002
        return embed_texts(list(input))


_embedding_function = SentenceTransformerEmbeddingFunction()


# ───────────────────────── CLIENT / COLLECTION ─────────────────────
def get_client() -> chromadb.ClientAPI:
    """Trả về ChromaDB PersistentClient dùng chung (singleton)."""
    global _client
    if _client is None:
        os.makedirs(CHROMA_DIR, exist_ok=True)
        _client = chromadb.PersistentClient(path=CHROMA_DIR)
    return _client


def get_collection(reset: bool = False):
    """
    Trả về collection ChromaDB dùng để lưu bài báo.

    Args:
        reset: nếu True, xoá collection cũ (nếu có) trước khi tạo lại
               (dùng khi muốn re-index toàn bộ dữ liệu từ đầu).
    """
    global _collection
    client = get_client()

    if reset:
        try:
            client.delete_collection(COLLECTION_NAME)
        except Exception:
            pass
        _collection = None

    if _collection is None:
        _collection = client.get_or_create_collection(
            name=COLLECTION_NAME,
            embedding_function=_embedding_function,
            metadata={"hnsw:space": "cosine"},
        )
    return _collection


def get_collection_count() -> int:
    """Trả về số lượng bài báo hiện đang có trong ChromaDB."""
    return get_collection().count()


# ───────────────────────── ĐỌC DỮ LIỆU CSV ─────────────────────────
def _load_dataframe(csv_path: str = CSV_PATH) -> pd.DataFrame:
    """Đọc cleaned_news.csv, đảm bảo đủ các cột cần thiết."""
    df = pd.read_csv(csv_path, encoding="utf-8-sig")
    for col in REQUIRED_COLUMNS:
        if col not in df.columns:
            df[col] = ""
    return df


def _safe_int(value: Any) -> int:
    """Chuyển giá trị bất kỳ (vd: NaN, '12.0', '13') về int an toàn."""
    try:
        if pd.isna(value):
            return 0
    except (TypeError, ValueError):
        pass
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return 0


def _row_id(idx: int, link: str) -> str:
    """
    Sinh id duy nhất cho mỗi bài báo, ưu tiên hash từ link (ổn định
    qua nhiều lần index lại) thay vì hash theo title vì title có thể
    trùng lặp/đã bị chuẩn hoá.
    """
    link = clean_text(link)
    if link:
        return "news_" + hashlib.md5(link.encode("utf-8")).hexdigest()
    return f"news_row_{idx}"


def _prepare_batch(batch: pd.DataFrame) -> Dict[str, List[Any]]:
    """
    Chuẩn bị ids, documents (văn bản dùng để embedding) và metadatas
    cho 1 batch dòng dữ liệu, sẵn sàng để add/upsert vào ChromaDB.
    """
    ids: List[str] = []
    documents: List[str] = []
    metadatas: List[Dict[str, Any]] = []

    for idx, row in batch.iterrows():
        title = clean_text(row.get("tieu_de"))
        content = clean_text(row.get("noi_dung"))
        if not title and not content:
            # Bỏ qua dòng rỗng hoàn toàn, không có gì để embedding
            continue

        link = clean_text(row.get("link"))
        doc_text = build_document_text(title, content)

        ids.append(_row_id(idx, link))
        documents.append(doc_text)
        metadatas.append(
            {
                "tieu_de": title or "Không có tiêu đề",
                "nguon": clean_text(row.get("nguon")) or "Không xác định",
                "ngay_dang": clean_text(row.get("ngay_dang")),
                "tac_gia": clean_text(row.get("tac_gia")) or "Không rõ tác giả",
                "link": link,
                "so_binh_luan": _safe_int(row.get("so_binh_luan")),
                "noi_dung_preview": content[:PREVIEW_CHARS],
            }
        )

    return {"ids": ids, "documents": documents, "metadatas": metadatas}


# ───────────────────────── INDEX DỮ LIỆU ───────────────────────────
def build_index(
    csv_path: str = CSV_PATH,
    batch_size: int = 64,
    reset: bool = False,
) -> Dict[str, Any]:
    """
    Đọc cleaned_news.csv, sinh embedding theo batch và nạp (upsert)
    toàn bộ bài báo vào ChromaDB.

    Args:
        csv_path: đường dẫn file cleaned_news.csv
        batch_size: số dòng xử lý mỗi lần (vừa đủ để encode nhanh,
                    vừa tránh tốn quá nhiều RAM)
        reset: nếu True, xoá toàn bộ index cũ trước khi nạp lại từ đầu

    Returns:
        dict thống kê: tổng số dòng đọc được, số bài đã index, tên collection
    """
    df = _load_dataframe(csv_path)
    collection = get_collection(reset=reset)

    total_rows = len(df)
    indexed = 0
    skipped = 0

    for start in range(0, total_rows, batch_size):
        batch = df.iloc[start : start + batch_size]
        prepared = _prepare_batch(batch)

        if not prepared["ids"]:
            skipped += len(batch)
            continue

        collection.upsert(
            ids=prepared["ids"],
            documents=prepared["documents"],
            metadatas=prepared["metadatas"],
        )
        indexed += len(prepared["ids"])
        skipped += len(batch) - len(prepared["ids"])

    return {
        "total_rows": total_rows,
        "indexed": indexed,
        "skipped": skipped,
        "collection": COLLECTION_NAME,
    }


# ───────────────────────── TÌM KIẾM NGỮ NGHĨA ──────────────────────
def _format_results(raw: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Chuyển kết quả thô từ ChromaDB.query() thành list[dict] gọn gàng."""
    ids = (raw.get("ids") or [[]])[0]
    metadatas = (raw.get("metadatas") or [[]])[0]
    distances = (raw.get("distances") or [[]])[0]
    documents = (raw.get("documents") or [[]])[0]

    results: List[Dict[str, Any]] = []
    for i, doc_id in enumerate(ids):
        meta = metadatas[i] if i < len(metadatas) else {}
        distance = distances[i] if i < len(distances) else None
        # Collection dùng cosine space → similarity = 1 - distance
        similarity = round(max(0.0, 1 - distance), 4) if distance is not None else None

        results.append(
            {
                "id": doc_id,
                "tieu_de": meta.get("tieu_de", ""),
                "nguon": meta.get("nguon", ""),
                "ngay_dang": meta.get("ngay_dang", ""),
                "tac_gia": meta.get("tac_gia", ""),
                "link": meta.get("link", ""),
                "so_binh_luan": meta.get("so_binh_luan", 0),
                "noi_dung_preview": meta.get("noi_dung_preview", ""),
                "similarity": similarity,
                "snippet": documents[i] if i < len(documents) else "",
            }
        )
    return results


def search(
    query: str,
    top_k: int = 5,
    source_filter: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Tìm kiếm ngữ nghĩa các bài báo gần nghĩa nhất với câu truy vấn.

    Args:
        query: câu truy vấn / từ khoá của người dùng
        top_k: số kết quả tối đa trả về
        source_filter: nếu có, chỉ lấy kết quả từ 1 nguồn báo (vd: "Vnexpress")

    Returns:
        list[dict] các bài báo phù hợp, sắp xếp theo độ tương đồng giảm dần
    """
    query = clean_text(query)
    if not query:
        return []

    collection = get_collection()
    where = {"nguon": source_filter} if source_filter else None

    raw = collection.query(
        query_texts=[query],
        n_results=top_k,
        where=where,
        include=["documents", "metadatas", "distances"],
    )
    return _format_results(raw)


# ───────────────────────── METADATA TIỆN ÍCH ───────────────────────
def get_sources() -> List[str]:
    """Trả về danh sách các nguồn báo (nguon) duy nhất đã được index."""
    collection = get_collection()
    data = collection.get(include=["metadatas"])
    sources = {
        m.get("nguon", "")
        for m in data.get("metadatas", [])
        if m.get("nguon")
    }
    return sorted(sources)


# ───────────────────────── CHẠY TRỰC TIẾP ─────────────────────────
if __name__ == "__main__":
    stats = build_index(reset=False)
    print(
        f"✅ Index hoàn tất: {stats['indexed']}/{stats['total_rows']} bài báo "
        f"đã được nạp vào collection '{stats['collection']}' "
        f"(bỏ qua {stats['skipped']} dòng rỗng)."
    )
