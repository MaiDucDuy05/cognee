# Cognee Database Tools - Hướng Dẫn Sử Dụng

## Tổng Quan

Cognee lưu dữ liệu qua **3 database** riêng biệt. Khi quá trình `cognify` bị gián đoạn, dữ liệu có thể bị lệch giữa các database, khiến Graph Search trả về "no evidence" trong khi dữ liệu thực sự tồn tại.

```mermaid
graph LR
    A["📄 Raw Data"] -->|cognify| B["📦 SQLite<br/>cognee_db"]
    A -->|cognify| C["🕸️ KuzuDB<br/>cognee_graph_kuzu"]
    A -->|cognify| D["🔍 LanceDB<br/>cognee.lancedb"]
    
    B -.->|"metadata"| E["Node/Edge Registry"]
    C -.->|"graph traversal"| F["GRAPH_COMPLETION"]
    D -.->|"vector search"| G["RAG_COMPLETION"]
    
    style B fill:#4CAF50,color:white
    style C fill:#f44336,color:white
    style D fill:#f44336,color:white
```

> [!WARNING]
> Nếu KuzuDB hoặc LanceDB trống trong khi SQLite có dữ liệu, **tất cả chế độ search sẽ thất bại** vì:
> - `GRAPH_COMPLETION` cần KuzuDB để duyệt đồ thị
> - `RAG_COMPLETION` cần LanceDB để tìm kiếm vector
> - Cả hai đều bắt đầu bằng vector search trong LanceDB

## Cấu Trúc Database

| Database | File | Chức Năng | Dung Lượng Kỳ Vọng |
|----------|------|-----------|---------------------|
| SQLite | `cognee_db` | Registry metadata (nodes, edges, datasets) | ~30MB |
| KuzuDB | `cognee_graph_kuzu/` | Graph engine cho traversal | ~50-100MB |
| LanceDB | `cognee.lancedb/` | Vector embeddings cho search | ~200MB+ |

## Các Lệnh

### 1. Inspect - Kiểm tra trạng thái

```bash
cd evals/src
$env:PYTHONPATH = "../.."; uv run python cognee_db_tools.py inspect
```

**Output mẫu khi bị lỗi:**
```
📦 [1/3] SQLite (cognee_db)
  ✅ Nodes: 11488
  ✅ Edges: 13603

🕸️ [2/3] KuzuDB (Graph Engine)  
  ❌ Nodes: 0          ← TRỐNG!
  ❌ Edges: 0          ← TRỐNG!

🔍 [3/3] LanceDB (Vector Store)
  ❌ Entity_name: NOT FOUND   ← TRỐNG!

DIAGNOSIS:
  ⚠️ SQLite has data but KuzuDB is EMPTY!
  ➡️ Run: python cognee_db_tools.py migrate
```

### 2. Migrate - Đồng bộ dữ liệu

```bash
# Full migration (KuzuDB + LanceDB) — chậm hơn vì phải gọi Embedding API
$env:PYTHONPATH = "../.."; uv run python cognee_db_tools.py migrate

# Chỉ migrate KuzuDB (nhanh, không cần Embedding API)
$env:PYTHONPATH = "../.."; uv run python cognee_db_tools.py migrate --skip-vectors
```

> [!IMPORTANT]
> LanceDB vector indexing cần gọi **Embedding API** (FPT Cloud endpoint) cho mỗi text.
> Với ~11,000 items, quá trình này mất khoảng **15-30 phút** tùy tốc độ API.
> Dùng `--skip-vectors` nếu chỉ muốn test Graph Search trước.

### 3. Verify - Xác nhận kết quả

```bash
$env:PYTHONPATH = "../.."; uv run python cognee_db_tools.py verify
```

**Output mẫu khi thành công:**
```
🕸️ KuzuDB:
  Total nodes: 6549
  Total edges: 11905
  Phone numbers: 500
  Entity nodes: 3660
  
  🧪 Graph traversal test:
     le000056 --[involved_phone]--> +15550000333
     +15550000333 --[is_a]--> phone_number

🔍 LanceDB:
  ✅ Entity_name: 3 results for 'U000062 device'
  ✅ DocumentChunk_text: 3 results for 'shared device'
```

## Quy Trình Sửa Lỗi Hoàn Chỉnh

```mermaid
flowchart TD
    A["Graph Search trả về<br/>'no evidence'"] --> B["Chạy inspect"]
    B --> C{SQLite có data?}
    C -->|Không| D["Chạy lại cognify"]
    C -->|Có| E{KuzuDB có data?}
    E -->|Có| F{LanceDB có data?}
    E -->|Không| G["Chạy migrate"]
    F -->|Có| H["Kiểm tra search_type<br/>và top_k config"]
    F -->|Không| I["Chạy migrate<br/>(full, không skip-vectors)"]
    G --> J["Chạy verify"]
    I --> J
    J --> K["Chạy benchmark lại"]
```

## Lưu Ý Quan Trọng

> [!CAUTION]
> **Không bao giờ bật `clean_start=True` trong `run_local_test.py` khi đã có dữ liệu!**  
> Flag này sẽ xóa sạch tất cả databases, buộc phải chạy lại `cognify` từ đầu.

> [!TIP]
> Khi benchmark, luôn set `SKIP_INDEXING=true` để tránh chạy lại cognify.
> Chỉ cần chạy cognify **một lần duy nhất** khi nạp dữ liệu mới.

## So Sánh Các Search Mode

| Mode | Cần KuzuDB? | Cần LanceDB? | Phù hợp cho |
|------|:-----------:|:------------:|-------------|
| `RAG_COMPLETION` | ❌ | ✅ | Text search đơn giản |
| `GRAPH_COMPLETION` | ✅ | ✅ | Multi-hop, quan hệ phức tạp |
| `GRAPH_SUMMARY_COMPLETION` | ✅ | ✅ | Kết hợp graph + summary |
| `TEMPORAL` | ✅ | ✅ | Dữ liệu có mốc thời gian |
| `GRAPH_COMPLETION_COT` | ✅ | ✅ | Chain-of-thought reasoning |

> [!NOTE]
> **Tất cả các mode** đều bắt đầu bằng vector search trong LanceDB để tìm "entry points".
> Nếu LanceDB trống, mọi mode đều thất bại — kể cả RAG_COMPLETION.

## Files Liên Quan

- [cognee_db_tools.py](file:///e:/project/GraphRAG/cognee-project/cognee/evals/src/cognee_db_tools.py) — Tool chính
- [run_local_test.py](file:///e:/project/GraphRAG/cognee-project/cognee/evals/src/run_local_test.py) — Benchmark runner
- [check_progress.py](file:///e:/project/GraphRAG/cognee-project/cognee/evals/src/check_progress.py) — Quick SQLite check
- [KuzuDB adapter](file:///e:/project/GraphRAG/cognee-project/cognee/cognee/infrastructure/databases/graph/kuzu/adapter.py) — Graph engine implementation
- [LanceDB adapter](file:///e:/project/GraphRAG/cognee-project/cognee/cognee/infrastructure/databases/vector/lancedb/LanceDBAdapter.py) — Vector engine implementation
