---
name: oss-benchmark
description: Research and compare 2-3 existing GitHub open-source projects (architecture, license, trade-offs) before implementing unfamiliar or complex features.
model: inherit
---

# OSS Benchmark (Before Reinventing the Wheel)

## Khi nào BẮT BUỘC dùng
- Gặp **tính năng lạ, phức tạp hoặc hạ tầng mới** (auth, queue, parser, sync engine, graph, scheduler...).
- **CẤM dùng** cho CRUD đơn giản, sửa UI nhỏ hoặc tác vụ đã có sẵn trong repo.
- **Đúng CLI:** Chỉ chạy trên `agy` (`--stage plan`, có `mcp-github`/web search) hoặc `claude`; **CẤM** giao `codex` Free tier.

## Quy trình 4 bước (Ghi vào `.ai/ASSESS.md`, tổng `<= 15` dòng)
1. **Tìm 2–3 repo GitHub liên quan** (ưu tiên repo còn active, stars/issues rõ ràng).
2. **Đối chiếu 4 cột trong `.ai/ASSESS.md`:**
   `| Repo / Stars / Active | Kiến trúc cốt lõi | License | Trade-offs & Rủi ro |`
3. **Kiểm tra License:**
   - Ưu tiên `MIT`, `Apache-2.0`, `BSD`.
   - **Cảnh báo cứng** nếu là `GPL`/`AGPL` (không nhúng trực tiếp vào dự án đóng/thương mại).
4. **Chốt quyết định (1 trong 3):**
   - **Install/Use:** Dùng thẳng package chính thức.
   - **Adapt Pattern:** Học kiến trúc/pattern rồi tự viết tối thiểu (giữ trần `<= 150` dòng/file, không copy cả repo).
   - **Build Minimal:** Chỉ tự viết khi cả 3 OSS đều quá nặng hoặc không khớp ràng buộc dự án.
