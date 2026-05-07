# Hướng dẫn chạy Cognee QA Benchmark trên Modal

Tài liệu này hướng dẫn quy trình từng bước để chạy các đợt đánh giá chất lượng Cognee RAG bằng hạ tầng Cloud Modal, sử dụng mô hình **Google Gemini**.

## 1. Cấu hình môi trường (.env)

Đảm bảo các biến môi trường trong file `.env` ở thư mục gốc được cấu hình đúng cho Gemini/LiteLLM:

```env
LLM_PROVIDER="gemini"
LLM_MODEL="gemini/gemini-1.5-flash"
LLM_API_KEY="KEY_CỦA_BẠN"

EMBEDDING_PROVIDER="gemini"
EMBEDDING_MODEL="gemini/text-embedding-004"
```

## 2. Giai đoạn 1: Chạy Benchmark (Tạo câu trả lời)

Mục tiêu là nạp dữ liệu (HotpotQA) vào Cognee và để nó trả lời các câu hỏi dựa trên Knowledge Graph.

1.  Mở Terminal tại thư mục: `cognee/evals/src`
2.  Chạy lệnh:
    ```powershell
    ..\..\.venv\Scripts\python -m modal run modal_apps\modal_qa_benchmark_cognee.py --corpus-limit 45 --batch-delay-seconds 2
    ```

### Các tham số tùy chỉnh:
*   `--corpus-limit <số>`: Giới hạn số đoạn văn bản nạp vào (Khuyên dùng: 5-10 cho tài khoản Free).
*   `--qa-limit <số>`: Giới hạn số câu hỏi cần trả lời.
*   `--runs <số>`: Số lần chạy lặp lại đợt benchmark này.

**Kết quả:** Sau khi hoàn thành, Terminal sẽ hiển thị tên thư mục kết quả, ví dụ:
`Created benchmark folder: /qa-benchmarks/cognee_cognee_graph_completion_20260424T163559Z/answers`
*(Hãy copy chuỗi ID: `cognee_cognee_graph_completion_20260424T163559Z`)*

---

## 3. Giai đoạn 2: Đánh giá & Chấm điểm (Evaluation)

Mục tiêu là so sánh câu trả lời của AI với đáp án chuẩn (Golden Answer) để tính điểm EM, F1 và Correctness.

1.  Chạy lệnh với ID thư mục vừa copy ở trên:
    ```powershell
    ..\..\.venv\Scripts\python -m modal run modal_apps\modal_evaluate_qa.py --benchmark-folder "ID_THƯ_MỤC_CỦA_BẠN"
    ```

**Lưu ý:** Phần này đã được cấu hình lại để dùng **DirectLLM (Gemini)** làm giám khảo chấm điểm, không yêu cầu OpenAI.

---

## 4. Xem và tải kết quả về máy

Kết quả chấm điểm chi tiết nằm trên ổ đĩa Cloud (Modal Volume).

1.  **Liệt kê các file đã chấm điểm:**
    ```powershell
    ..\..\.venv\Scripts\modal volume ls qa-benchmarks "ID_THƯ_MỤC/evaluated"
    ```
2.  **Tải file kết quả (.json) về máy:**
    ```powershell
    ..\..\.venv\Scripts\modal volume get qa-benchmarks "ID_THƯ_MỤC/evaluated/evaluated_run_001.json" .
    ```

---

## 5. Các lỗi thường gặp

*   **Quota Exceeded (429):** Bạn đã vượt quá giới hạn 100 requests/phút của Gemini Free Tier. Hãy giảm `corpus_limit` xuống thấp hơn (ví dụ: 1-5).
*   **ModuleNotFoundError:** Nếu thiếu thư viện trên Cloud, hãy bổ sung vào file `modal_apps/modal_image.py` trong phần `.pip_install()`.
*   **Model Not Found:** Đảm bảo tên model trong `.env` luôn có tiền tố `gemini/` (ví dụ: `gemini/gemini-1.5-flash`).
