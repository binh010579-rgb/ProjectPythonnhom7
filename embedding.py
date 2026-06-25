"""
embedding.py
----------------------------------------------------------------------
Module chịu trách nhiệm sinh embedding (vector hoá ngữ nghĩa) cho văn bản
tiếng Việt, dùng cho hệ thống tìm kiếm tin tức ngữ nghĩa (semantic search).

Mô hình sử dụng : sentence-transformers/all-MiniLM-L6-v2
Mô hình được load 1 lần duy nhất (singleton) để tránh tốn thời gian / RAM
khi được gọi nhiều lần từ vector_db.py và app.py.
----------------------------------------------------------------------
"""

import re
from typing import List, Optional, Union

from sentence_transformers import SentenceTransformer

# Tên mô hình embedding dùng cho toàn bộ hệ thống
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

# Số ký tự tối đa lấy từ nội dung bài báo để ghép cùng tiêu đề khi tạo
# văn bản dùng để embedding. Giúp vector mang đủ ngữ nghĩa nhưng không
# quá nặng / chậm khi index hàng nghìn bài báo.
MAX_CONTENT_CHARS = 800

# Singleton model, chỉ khởi tạo khi cần dùng lần đầu
_model: Optional[SentenceTransformer] = None


def get_model() -> SentenceTransformer:
    """
    Trả về instance SentenceTransformer dùng chung cho toàn bộ ứng dụng.
    Mô hình chỉ được tải (download/load) đúng 1 lần (lazy singleton).
    """
    global _model
    if _model is None:
        _model = SentenceTransformer(MODEL_NAME)
    return _model


def clean_text(text: Union[str, None]) -> str:
    """
    Làm sạch văn bản cơ bản trước khi embedding:
    - Ép về string, loại bỏ None / NaN / "None" / "null"
    - Gộp khoảng trắng thừa, xuống dòng, tab thành 1 dấu cách
    - Trim hai đầu chuỗi
    """
    if text is None:
        return ""
    text = str(text)
    if text.strip().lower() in ("nan", "none", "null"):
        return ""
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def build_document_text(
    title: str,
    content: str,
    max_content_chars: int = MAX_CONTENT_CHARS,
) -> str:
    """
    Ghép tiêu đề (tieu_de) + phần đầu nội dung (noi_dung) thành 1 đoạn
    văn bản dùng để sinh embedding cho mỗi bài báo.

    Tiêu đề được đặt lên đầu để mô hình ưu tiên ngữ nghĩa của tiêu đề,
    đồng thời cắt ngắn nội dung để tránh vector bị "loãng" nghĩa khi
    nội dung bài báo quá dài.
    """
    title = clean_text(title)
    content = clean_text(content)[:max_content_chars]
    if title and content:
        return f"{title}. {content}"
    return title or content


def embed_text(text: str) -> List[float]:
    """
    Sinh embedding cho 1 đoạn văn bản.
    Trả về vector dạng list[float] (đã normalize) để dùng cosine similarity.
    """
    model = get_model()
    vector = model.encode(clean_text(text), normalize_embeddings=True)
    return vector.tolist()


def embed_texts(
    texts: List[str],
    batch_size: int = 32,
    show_progress_bar: bool = False,
) -> List[List[float]]:
    """
    Sinh embedding cho nhiều đoạn văn bản theo batch (dùng khi index toàn
    bộ cleaned_news.csv vào ChromaDB).

    Trả về list các vector (mỗi vector là list[float]).
    """
    model = get_model()
    cleaned = [clean_text(t) for t in texts]
    vectors = model.encode(
        cleaned,
        batch_size=batch_size,
        normalize_embeddings=True,
        show_progress_bar=show_progress_bar,
    )
    return vectors.tolist()


def embed_query(query: str) -> List[float]:
    """
    Sinh embedding cho câu truy vấn tìm kiếm của người dùng.
    Tách riêng hàm này (dù hiện tại chỉ gọi lại embed_text) để dễ mở rộng
    sau này, ví dụ thêm prefix đặc thù cho query nếu đổi sang mô hình khác.
    """
    return embed_text(query)
