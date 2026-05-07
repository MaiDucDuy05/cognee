# Báo Cáo Phân Tích Chi Tiết Thư Viện Lõi Cognee

## 1. Tổng Quan Kiến Trúc

Cognee là một hệ thống **AI Memory** biến văn bản thô thành **Knowledge Graph** (Bản đồ kiến thức) để AI có thể "nhớ" và suy luận. Kiến trúc được chia thành 4 lớp chính:

```mermaid
graph TD
    A["API Layer<br/>(Cổng giao tiếp)"] --> B["Modules Layer<br/>(Logic nghiệp vụ)"]
    B --> C["Tasks Layer<br/>(Quy trình thực thi)"]
    C --> D["Infrastructure Layer<br/>(Hạ tầng kỹ thuật)"]
    D --> E["FPT Cloud / OpenAI / Gemini"]
    D --> F["LanceDB / Neo4j / KuzuGraph"]
```

---

## 2. Lớp API (`cognee/api/`)

### 2.1 Public API — File [__init__.py](file:///e:/project/cognee-project/cognee/cognee/__init__.py)

Đây là "mặt tiền" của Cognee. Khi bạn viết `import cognee`, tất cả các hàm sau được export:

| Hàm | Mô tả |
|-----|--------|
| `cognee.add()` | Nạp dữ liệu (văn bản, file, URL) |
| `cognee.cognify()` | Xây dựng Knowledge Graph từ dữ liệu đã nạp |
| `cognee.search()` | Tìm kiếm và trả lời câu hỏi |
| `cognee.prune()` | Xóa sạch toàn bộ dữ liệu |
| `cognee.remember()` | API v2 — Lưu nhớ thông tin |
| `cognee.recall()` | API v2 — Gợi nhớ thông tin |
| `cognee.forget()` | API v2 — Quên thông tin |

### 2.2 Hàm `add()` — File [add.py](file:///e:/project/cognee-project/cognee/cognee/api/v1/add/add.py)

**Chức năng**: Nạp dữ liệu thô vào hệ thống.

**Đầu vào hỗ trợ**: Chuỗi văn bản, đường dẫn file (PDF, DOCX, CSV, ảnh, âm thanh), URL, file nhị phân.

**Luồng xử lý**:
1. `resolve_data_directories()` — Quét thư mục, phân giải đường dẫn file
2. `ingest_data()` — Trích xuất nội dung từ file, lưu vào dataset
3. Gán quyền truy cập cho user

```python
# Ví dụ sử dụng
await cognee.add("Hà Nội là thủ đô của Việt Nam")
await cognee.add("/path/to/document.pdf", dataset_name="bao_cao")
```

### 2.3 Hàm `cognify()` — File [cognify.py](file:///e:/project/cognee-project/cognee/cognee/api/v1/cognify/cognify.py)

**Chức năng**: Biến dữ liệu thô thành Knowledge Graph thông minh.

**Pipeline mặc định** (hàm `get_default_tasks()`, dòng 304-334):

```python
default_tasks = [
    Task(classify_documents),              # Bước 1: Phân loại tài liệu
    Task(extract_chunks_from_documents),   # Bước 2: Cắt nhỏ văn bản
    Task(extract_graph_from_data),         # Bước 3: Trích xuất đồ thị tri thức (dùng LLM)
    Task(summarize_text),                  # Bước 4: Tóm tắt nội dung (dùng LLM)
    Task(add_data_points),                 # Bước 5: Lưu vào DB (Graph + Vector)
    Task(extract_dlt_fk_edges),            # Bước 6: Xử lý quan hệ dữ liệu có cấu trúc
]
```

### 2.4 Hàm `search()` — File [search.py](file:///e:/project/cognee-project/cognee/cognee/api/v1/search/search.py)

**Chức năng**: Tìm kiếm thông tin và trả lời câu hỏi.

**Các chế độ tìm kiếm (SearchType)**:

| SearchType | Tốc độ | Mô tả |
|------------|--------|--------|
| `GRAPH_COMPLETION` | Chậm | Dùng LLM + Knowledge Graph để suy luận. **Chế độ mặc định**. |
| `RAG_COMPLETION` | Trung bình | RAG truyền thống, tìm chunk liên quan rồi gửi LLM |
| `CHUNKS` | Nhanh | Trả về các đoạn văn bản gốc liên quan nhất |
| `SUMMARIES` | Nhanh | Trả về các bản tóm tắt đã được tạo sẵn |
| `CODE` | Trung bình | Chuyên biệt cho tìm kiếm code |
| `CYPHER` | Nhanh | Truy vấn trực tiếp Graph DB bằng ngôn ngữ Cypher |
| `FEELING_LUCKY` | Biến đổi | Tự động chọn chế độ tìm kiếm phù hợp nhất |

---

## 3. Lớp Modules (`cognee/modules/`)

### 3.1 Module Chunking — File [TextChunker.py](file:///e:/project/cognee-project/cognee/cognee/modules/chunking/TextChunker.py)

**Chức năng**: Cắt văn bản thành các đoạn nhỏ (chunks) theo đơn vị đoạn văn (paragraph).

**Thuật toán**:
1. Đọc văn bản từ tài liệu
2. Chia theo đoạn văn bằng hàm `chunk_by_paragraph()`
3. Gộp các đoạn văn liên tiếp cho đến khi đạt `max_chunk_size` (giới hạn token)
4. Tạo đối tượng `DocumentChunk` chứa: ID, text, kích thước, thứ tự chunk

**Ý nghĩa**: Đây là bước quan trọng vì LLM có giới hạn về số token xử lý được trong một lần. Việc cắt nhỏ giúp xử lý từng phần mà không bị mất ngữ cảnh.

### 3.2 Module Retrieval — Thư mục [retrieval/](file:///e:/project/cognee-project/cognee/cognee/modules/retrieval)

Chứa **14 loại Retriever** khác nhau. Quan trọng nhất là:

#### GraphCompletionRetriever — File [graph_completion_retriever.py](file:///e:/project/cognee-project/cognee/cognee/modules/retrieval/graph_completion_retriever.py)

**Chức năng**: Tìm kiếm dựa trên Knowledge Graph và tạo câu trả lời bằng LLM.

**Luồng 3 bước**:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant R as Retriever
    participant V as Vector DB
    participant G as Graph DB
    participant L as LLM (FPT/OpenAI)
    
    U->>R: search("Thủ đô VN?")
    R->>V: Tìm vector gần nhất (brute_force_triplet_search)
    V-->>R: Trả về các Node ID liên quan
    R->>G: Lấy các Edge (quan hệ) xung quanh Node
    G-->>R: Trả về Triplets (Hà Nội → là_thủ_đô → Việt Nam)
    R->>R: resolve_edges_to_text() → Chuyển thành văn bản
    R->>L: Gửi context + câu hỏi
    L-->>R: "Thủ đô của Việt Nam là Hà Nội"
    R-->>U: Trả về câu trả lời
```

**Các phương thức chính**:
- `get_retrieved_objects()` — Tìm các triplet liên quan trong graph
- `get_context_from_objects()` — Chuyển triplet thành văn bản ngữ cảnh
- `get_completion_from_context()` — Gửi ngữ cảnh + câu hỏi cho LLM để tạo câu trả lời

### 3.3 Module Pipelines — File [pipeline.py](file:///e:/project/cognee-project/cognee/cognee/modules/pipelines/operations/pipeline.py)

**Chức năng**: Điều phối việc chạy các Task theo thứ tự.

**Cơ chế**:
- Nhận danh sách `Task` và `Dataset`
- Kiểm tra quyền truy cập của user
- Chạy pipeline cho từng dataset một
- Hỗ trợ caching (không chạy lại nếu đã xử lý)
- Hỗ trợ chạy nền (background) cho dataset lớn

---

## 4. Lớp Tasks (`cognee/tasks/`)

### 4.1 Task `extract_graph_from_data` — File [extract_graph_from_data.py](file:///e:/project/cognee-project/cognee/cognee/tasks/graph/extract_graph_from_data.py)

**Chức năng**: Dùng LLM để trích xuất Knowledge Graph từ văn bản.

**Luồng xử lý**:
1. Nhận danh sách `DocumentChunk` (đã được cắt nhỏ)
2. Gọi `extract_content_graph()` cho từng chunk — **Đây là nơi LLM được gọi**
3. LLM trả về danh sách Node (thực thể) và Edge (quan hệ)
4. Lọc bỏ Edge không hợp lệ (thiếu source hoặc target)
5. Áp dụng Ontology Resolver để chuẩn hóa tên thực thể
6. Gọi `integrate_chunk_graphs()` để gộp vào graph chung

### 4.2 Task `summarize_text` — File [summarize_text.py](file:///e:/project/cognee-project/cognee/cognee/tasks/summarization/summarize_text.py)

**Chức năng**: Dùng LLM để tóm tắt nội dung từng chunk.

**Cơ chế**: Gọi `extract_summary()` song song cho tất cả chunk, tạo ra các đối tượng `TextSummary` liên kết ngược với chunk gốc.

### 4.3 Task `add_data_points` — File [add_data_points.py](file:///e:/project/cognee-project/cognee/cognee/tasks/storage/add_data_points.py)

**Chức năng**: Lưu dữ liệu vào cả Graph DB và Vector DB.

**Luồng xử lý**:
1. Trích xuất Node và Edge từ các DataPoint
2. Loại bỏ trùng lặp (`deduplicate_nodes_and_edges`)
3. Lưu Node vào Graph DB + tạo vector embedding và lưu vào Vector DB
4. Lưu Edge vào Graph DB + tạo vector embedding cho Edge
5. Nếu bật `embed_triplets`: Tạo Triplet dạng `"A → quan_hệ → B"` và index riêng

---

## 5. Lớp Infrastructure (`cognee/infrastructure/`)

### 5.1 LLM Engine — Thư mục `infrastructure/llm/`

Chứa code kết nối với các nhà cung cấp AI:
- **Config**: Đọc biến môi trường `LLM_PROVIDER`, `LLM_MODEL`, `LLM_ENDPOINT`, `LLM_API_KEY`
- **Extraction**: Gọi LLM để trích xuất graph và tóm tắt
- **Tokenizer**: Đếm số token (TikToken, HuggingFace, Mistral)
- **Prompts**: Chứa các file `.txt` hướng dẫn LLM cách trả lời

### 5.2 Embedding Engine — File [LiteLLMEmbeddingEngine.py](file:///e:/project/cognee-project/cognee/cognee/infrastructure/databases/vector/embeddings/LiteLLMEmbeddingEngine.py)

**Chức năng**: Biến văn bản thành vector số để tìm kiếm.

**Cấu hình**: Đọc từ `EMBEDDING_PROVIDER`, `EMBEDDING_MODEL`, `EMBEDDING_ENDPOINT`, `EMBEDDING_API_KEY`, `EMBEDDING_DIMENSIONS`.

**Phương thức chính**:
- `embed_text(texts)` — Gọi API embedding (FPT/OpenAI) để chuyển văn bản thành vector
- `get_tokenizer()` — Khởi tạo tokenizer phù hợp với model
- `get_vector_size()` — Trả về kích thước vector (1024 cho FPT, 3072 cho OpenAI)

### 5.3 Database Engines — Thư mục `infrastructure/databases/`

| Thư mục | Chức năng | Ví dụ |
|---------|-----------|-------|
| `vector/` | Lưu trữ và tìm kiếm vector | LanceDB, Qdrant, ChromaDB |
| `graph/` | Lưu trữ Knowledge Graph (Node + Edge) | KuzuGraph, Neo4j |
| `relational/` | Lưu metadata, user, dataset | SQLite, PostgreSQL |
| `hybrid/` | Kết hợp graph + vector trong một engine | FalkorDB |

---

## 6. Sơ Đồ Luồng Dữ Liệu Toàn Bộ Pipeline

```mermaid
flowchart TB
    subgraph INPUT["Đầu vào"]
        A1["Văn bản"] 
        A2["File PDF/DOCX"]
        A3["URL"]
    end

    subgraph ADD["cognee.add()"]
        B1["resolve_data_directories<br/>Phân giải đường dẫn"]
        B2["ingest_data<br/>Trích xuất nội dung"]
    end

    subgraph COGNIFY["cognee.cognify()"]
        C1["classify_documents<br/>Phân loại tài liệu"]
        C2["extract_chunks<br/>Cắt nhỏ văn bản"]
        C3["extract_graph ⚡LLM<br/>Trích xuất Knowledge Graph"]
        C4["summarize_text ⚡LLM<br/>Tóm tắt nội dung"]
        C5["add_data_points<br/>Lưu vào Database"]
    end

    subgraph SEARCH["cognee.search()"]
        D1["Vector Search<br/>Tìm kiếm tương tự"]
        D2["Graph Traversal<br/>Duyệt đồ thị"]
        D3["LLM Completion ⚡LLM<br/>Tạo câu trả lời"]
    end

    subgraph STORAGE["Lưu trữ"]
        E1[("Vector DB<br/>(LanceDB)")]
        E2[("Graph DB<br/>(KuzuGraph)")]
        E3[("Relational DB<br/>(SQLite)")]
    end

    INPUT --> ADD
    B1 --> B2
    ADD --> COGNIFY
    C1 --> C2 --> C3 --> C4 --> C5
    C5 --> E1
    C5 --> E2
    C5 --> E3
    SEARCH --> E1
    SEARCH --> E2
    D1 --> D2 --> D3
```

> [!NOTE]
> Các bước có biểu tượng ⚡LLM là nơi hệ thống gọi API đến FPT Cloud (SaoLa4-small) hoặc nhà cung cấp LLM khác.

---

## 7. Cấu Hình Hiện Tại Của Bạn

| Thành phần | Giá trị | Mô tả |
|------------|---------|-------|
| LLM Provider | `openai` (tương thích) | Giao thức OpenAI-compatible |
| LLM Model | `SaoLa4-small` | Model LLM của FPT Cloud |
| LLM Endpoint | `https://mkp-api.fptcloud.com/v1` | Server FPT |
| Embedding Model | `multilingual-e5-large` | Model embedding đa ngôn ngữ của FPT |
| Embedding Dimensions | `1024` | Kích thước vector |
| Vector DB | LanceDB (mặc định) | DB vector nhẹ, chạy local |
| Graph DB | KuzuGraph (mặc định) | DB đồ thị nhúng |
