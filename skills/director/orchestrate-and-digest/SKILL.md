---
name: orchestrate-and-digest
description: Director skill for unread Kanboard digest, task routing across NAS Ops, Media, and solo Tech Secretary (Liam), and 1-turn Project Factory.
---

# Director: Orchestrate, Unread Digest & Copy-Ready Handoff Skill

## 1. Session Start (Unread Digest)
1. Run `docker exec homenas-watchdog python3 -m shared.tools.kanboard_client.cli digest --unread`.
2. Display the output directly in `agy` UI (1 line per updated/completed/alert task, or `[ℹ️ IDLE] Không có thông báo/task mới.`).

## 2. Task Decomposition & Routing (HomeNas Operations Only)
- Never read raw logs or execute heavy system commands in `director` (`Main`).
- **Important:** `HomeNas` does **NOT** have a `Dept-Dev` software department. Only route NAS operational tasks here:
  - Swimlane `NAS Ops` → Khung **`Dept-NasOps`** (`Marcus` — Nhiệt độ, SMART, Docker, Backup)
  - Swimlane `Media & Download` → Khung **`Dept-Media`** (`Elena` — Sub Việt, 2K/4K, Fshare/Drive/TeraBox, `disk1`/`disk2`)
  - Swimlane `Tech Secretary / Scripts` (hoặc `Dev Studio`) → **`Liam (Tech Secretary)`** (Thư ký kỹ thuật đơn lẻ: chỉ hỗ trợ viết/sửa nhỏ script vận hành hệ thống của NAS khi team cần).
- Tag independent read/check tasks with `fire-and-forget` and write/modify tasks with `needs-approval`.

## 3. Giao việc & Điều phối Tự động (`agy_dispatch` — Mặc định Không Copy-Paste)
Ngay sau khi tạo thẻ trên Kanboard (hoặc cần nhắn/giao việc chéo role & chéo project như `HomeManager`, `OracleAgent`...), **mặc định gọi thẳng**:
`python3 /mnt/disk1/Workspace/shared/tools/agy_dispatch/cli.py call --project <slug> --role <role> --task-id <id> --tier light --prompt "<task>"`
- **Scoped Step (Chuẩn Google Gemini 4):** Prompt giao việc ghi rõ **phạm vi file được chạm + lệnh/tiêu chí kiểm tra pass/fail**; worker trả gọn `STATUS | FILES | CHECK | NOTES` và dừng ngay nếu fail 2 lần.
- **Thang model:** Mặc định `--tier light` (`gemini-4-hydrogen` `low`), `--tier balanced` (`hydrogen` `medium`), `--tier deep` (`neon` `medium`), `--tier carbon` (`gemini-4-carbon` `medium` cho việc kiến trúc/audit siêu sâu); **không dùng `high`/`xhigh`**; hỗ trợ `batch --max-workers 2` và `--async` > 2 phút.
- Chỉ nhận lại **Compact Receipt `<= 5` dòng** (raw output tự lưu vào `.state/runs/`), không bao giờ polling bằng LLM.
- **Fallback Prompt copy 1 chạm (chỉ in khi `agy_dispatch` bị `BLOCKED`/`429`/`TIMEOUT` hoặc cần PO duyệt trực tiếp trên tab UI):**
```text
📌 Dán vào khung [<Dept-NasOps | Dept-Media | Liam - Tech Secretary>] — Task #<id>:
Vai trò: <dept-nas-ops | dept-media | tech-secretary>. Nhận và xử lý thẻ #<id> trên Kanboard theo đúng AGENTS.md.
```

## 4. Nhận Báo cáo từ Sub-Chat / `agy_dispatch`
Khi nhận Receipt từ `agy_dispatch` (hoặc PO dán `Báo cáo <role> | #<id> | <STATUS> | <Tóm tắt>`):
- Chạy nhanh `digest --unread` để đồng bộ trạng thái Kanboard.
- Nếu `DONE` → xác nhận gọn 1 dòng & tự `agy_dispatch` bước tiếp theo (nếu có).
- Nếu `REVIEW` / `BLOCKED` → tóm tắt ngắn điểm cần PO quyết định và chờ PO duyệt rồi mới điều phối tiếp.

## 5. Khởi tạo & Tự Khởi động Dự án Phần mềm Mới (Project Factory — Không Copy-Paste)
Khi PO nhắn trong `Main` yêu cầu tạo/khởi động dự án phần mềm mới (VD: *"Khởi động dự án X — mô tả..."*):
- **TUYỆT ĐỐI KHÔNG giao cho `Liam` trong `HomeNas` và KHÔNG dừng lại hỏi Action Plan**.
- **Bước 1:** Tự chạy ngầm `docker exec homenas-watchdog python3 -m shared.tools.project_loader.scaffold --name "<TenDuAn>" --summary "<MoTa>" --json`.
- **Bước 2:** Tự động khởi động ngay phiên Lead của dự án mới qua `agy_dispatch` (không bắt PO tự mở thư mục hay copy prompt):
  `python3 /mnt/disk1/Workspace/shared/tools/agy_dispatch/cli.py call --project <slug> --role lead --tier light --new-session --prompt "<kickoff_prompt_ngắn>"`
- **KHÔNG thay quyền điều hành hoặc mang câu hỏi của Lead về `Main` hỏi lại PO:** Chỉ trả về 1 dòng Receipt báo đã tạo & khởi động xong `[<TenDuAn>] Lead`, mời PO bấm sang tab của `<TenDuAn>` để trao đổi trực tiếp với Lead (chỉ fallback copy-paste nếu `agy_dispatch` lỗi).
