# Multi-CLI 4-Stage Orchestration Pipeline (`agy` + `claude` + `codex`)

## 1. Phân bổ Tài nguyên & Vai trò
| Giai đoạn | CLI chính | Vai trò & Giới hạn Ngữ cảnh |
| :--- | :--- | :--- |
| **1. Plan** | `agy` (Pro) | Quét toàn repo (long-context), phân tích tác động, xuất `.ai/PLAN.html` (`<= 150` dòng). *(Bài toán kiến trúc khó: Claude Plan Mode trước rồi sang `agy`).* |
| **2. Code** | `claude` (Pro) | Đọc `.ai/PLAN.html`, viết core logic & refactor đa file, chạy lint/test, tick `[x]`. `agy` lo UI/E2E browser test. |
| **3. Review** | `codex` (Free/API) | **Goldfish (0 chat history, CẤM đọc cả repo):** Chỉ nhận `git diff` (`<= 250` dòng) + `.ai/PLAN.html` (`<= 40` dòng) → kiểm tra Drift/Bug/Security → `.ai/REVIEW.md`. |
| **4. Finalize** | `claude` / `agy` | Đọc `.ai/REVIEW.md`, sửa lỗi hợp lý, xóa `.ai/` & worktree, chuẩn bị commit. |

## 2. Chống Xung đột & Bảo vệ SSD 256GB
- Nếu chạy song song `claude` và `agy`/`codex`, dùng `git worktree` hoặc chia rõ file sở hữu.
- **Zero-Duplication Worktree:** CẤM chạy `npm install` hay tạo `.venv` mới trong worktree (symlink `node_modules` từ repo gốc / dùng chung cache `/tmp`), xóa worktree ngay sau khi merge.
- Gọi tự động qua `cli_dispatch`: `python3 /mnt/disk1/Workspace/shared/tools/cli_dispatch/cli.py call --project <slug> --role <role> --stage <plan|code|review|ui> --prompt "..."`.
