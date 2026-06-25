/* ============================================================
   NewsSemanticSearch — script.js
   Gọi API /api/search, /api/stats và render các trạng thái:
   idle (ban đầu) → loading → error / empty / danh sách kết quả.
   ============================================================ */

(() => {
    "use strict";

    const form = document.getElementById("search-form");
    const input = document.getElementById("search-input");
    const sourceSelect = document.getElementById("source-filter");
    const topkSelect = document.getElementById("topk-select");
    const resultsArea = document.getElementById("results-area");
    const searchMeta = document.getElementById("search-meta");
    const corpusCount = document.getElementById("corpus-count");

    /** Xoá toàn bộ nội dung hiện tại trong khu vực kết quả. */
    function clearResults() {
        resultsArea.replaceChildren();
    }

    /** Render 1 "state panel" dùng chung cho idle / empty / error. */
    function renderStatePanel({ emoji, title, hint, isError = false }) {
        clearResults();
        const panel = document.createElement("div");
        panel.className = "state-panel" + (isError ? " state-error" : "");

        const emojiEl = document.createElement("span");
        emojiEl.className = "state-emoji";
        emojiEl.textContent = emoji;
        emojiEl.setAttribute("aria-hidden", "true");

        const strong = document.createElement("strong");
        strong.textContent = title;

        const hintEl = document.createElement("p");
        hintEl.style.margin = "8px 0 0";
        hintEl.textContent = hint;

        panel.append(emojiEl, strong, hintEl);
        resultsArea.appendChild(panel);
    }

    function renderIdleState() {
        renderStatePanel({
            emoji: "🛰️",
            title: "Nhập một câu hỏi hoặc từ khoá để bắt đầu",
            hint: "Hệ thống tìm theo ý nghĩa, nên bạn có thể hỏi gần như cả câu, ví dụ: “những vụ rò rỉ dữ liệu liên quan tới Apple”.",
        });
    }

    function renderLoadingState() {
        clearResults();
        for (let i = 0; i < 3; i += 1) {
            const skeleton = document.createElement("div");
            skeleton.className = "skeleton-card";
            resultsArea.appendChild(skeleton);
        }
        searchMeta.textContent = "Đang tìm kiếm ngữ nghĩa…";
    }

    function renderErrorState(message) {
        renderStatePanel({
            emoji: "⚠️",
            title: "Không thể hoàn tất tìm kiếm",
            hint: message || "Đã có lỗi xảy ra. Vui lòng thử lại sau.",
            isError: true,
        });
    }

    function renderEmptyState(query) {
        renderStatePanel({
            emoji: "🔍",
            title: `Không tìm thấy bài báo phù hợp với "${query}"`,
            hint: "Thử dùng từ khoá ngắn hơn, đổi nguồn lọc, hoặc diễn đạt câu hỏi theo cách khác.",
        });
    }

    /** Định dạng ngày đăng (vd: "2026-06-24 00:00:00" → "24/06/2026"). */
    function formatDate(raw) {
        if (!raw) return "Không rõ ngày";
        const match = String(raw).match(/(\d{4})-(\d{2})-(\d{2})/);
        if (match) {
            const [, y, m, d] = match;
            return `${d}/${m}/${y}`;
        }
        return String(raw);
    }

    function formatComments(count) {
        const n = Number(count) || 0;
        return `${n.toLocaleString("vi-VN")} bình luận`;
    }

    /** Tạo 1 result-card DOM node từ 1 item kết quả trả về từ API. */
    function buildResultCard(item) {
        const card = document.createElement("article");
        card.className = "result-card";

        // Match gauge (vòng cung % tương đồng)
        const pct = item.similarity != null ? Math.round(item.similarity * 100) : null;
        const gauge = document.createElement("div");
        gauge.className = "match-gauge";
        gauge.style.setProperty("--pct", String(pct ?? 0));
        const gaugeValue = document.createElement("span");
        gaugeValue.className = "match-gauge-value";
        gaugeValue.textContent = pct != null ? `${pct}%` : "—";
        gauge.appendChild(gaugeValue);

        // Phần nội dung bên phải
        const body = document.createElement("div");
        body.className = "result-body";

        const header = document.createElement("div");
        header.className = "result-header";
        const badge = document.createElement("span");
        badge.className = "badge badge-source";
        badge.textContent = item.nguon || "Không xác định";
        header.appendChild(badge);

        const titleEl = document.createElement("h3");
        titleEl.className = "result-title";
        if (item.link) {
            const link = document.createElement("a");
            link.href = item.link;
            link.target = "_blank";
            link.rel = "noopener noreferrer";
            link.textContent = item.tieu_de || "Không có tiêu đề";
            titleEl.appendChild(link);
        } else {
            titleEl.textContent = item.tieu_de || "Không có tiêu đề";
        }

        const meta = document.createElement("p");
        meta.className = "result-meta";
        const metaParts = [
            formatDate(item.ngay_dang),
            item.tac_gia || "Không rõ tác giả",
            formatComments(item.so_binh_luan),
        ];
        metaParts.forEach((part, i) => {
            const span = document.createElement("span");
            span.textContent = part;
            meta.appendChild(span);
            if (i < metaParts.length - 1) {
                const dot = document.createElement("span");
                dot.className = "dot";
                dot.textContent = "·";
                meta.appendChild(dot);
            }
        });

        const snippet = document.createElement("p");
        snippet.className = "result-snippet";
        snippet.textContent = item.noi_dung_preview || "";

        body.append(header, titleEl, meta, snippet);
        card.append(gauge, body);
        return card;
    }

    function renderResults(items) {
        clearResults();
        const fragment = document.createDocumentFragment();
        items.forEach((item) => fragment.appendChild(buildResultCard(item)));
        resultsArea.appendChild(fragment);
    }

    /** Gọi API /api/search và render kết quả tương ứng. */
    async function runSearch(query, topK, source) {
        renderLoadingState();

        const params = new URLSearchParams({ q: query, top_k: String(topK) });
        if (source) params.set("nguon", source);

        try {
            const res = await fetch(`/api/search?${params.toString()}`);
            if (!res.ok) {
                const errBody = await res.json().catch(() => null);
                throw new Error(errBody?.detail || `Lỗi server (mã ${res.status})`);
            }
            const data = await res.json();

            if (!data.results || data.results.length === 0) {
                renderEmptyState(query);
                searchMeta.textContent = "";
                return;
            }

            renderResults(data.results);
            searchMeta.textContent = `Tìm thấy ${data.total} kết quả phù hợp nhất · ${data.elapsed_ms} ms`;
        } catch (err) {
            renderErrorState(err.message);
            searchMeta.textContent = "";
        }
    }

    /** Tải số lượng bài báo hiện có trong ChromaDB để hiển thị ở header. */
    async function loadCorpusStats() {
        try {
            const res = await fetch("/api/stats");
            if (!res.ok) throw new Error("stats unavailable");
            const data = await res.json();
            const total = Number(data.total_documents) || 0;
            corpusCount.textContent = `${total.toLocaleString("vi-VN")} bài báo đã được vector hoá`;
        } catch {
            corpusCount.textContent = "đang chờ dữ liệu sẵn sàng…";
        }
    }

    form.addEventListener("submit", (event) => {
        event.preventDefault();
        const query = input.value.trim();
        if (!query) return;
        runSearch(query, topkSelect.value, sourceSelect.value);
    });

    document.addEventListener("DOMContentLoaded", () => {
        renderIdleState();
        loadCorpusStats();
    });

    // Trường hợp script được load sau khi DOMContentLoaded đã bắn (defer/late load)
    if (document.readyState !== "loading") {
        renderIdleState();
        loadCorpusStats();
    }
})();
