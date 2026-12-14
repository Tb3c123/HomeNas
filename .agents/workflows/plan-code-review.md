# Workflow: `/plan-code-review` (3-CLI Handoff)

## Template `.ai/PLAN.md` (`<= 150` dòng)
```markdown
# PLAN: <Tên tính năng>
- **Mục tiêu & Ràng buộc:** <1-2 dòng, <= 150 dòng/file>
- **Files chạm tới:** <liệt kê file tạo/sửa>
- **Checklist:**
  - [ ] Bước 1: ...
  - [ ] Bước 2: ...
- **Nghiệm thu & Test:** <lệnh test / tiêu chí PASS>
```

## Prompt Handoff Mẫu
1. **Gửi `agy` (Plan):** `Đọc codebase và xuất kế hoạch vào .ai/PLAN.md (<= 80 dòng) theo mẫu chuẩn.`
2. **Gửi `claude` (Code):** `Đọc .ai/PLAN.md, thực thi từng bước, chạy lint/test với /tmp cache và tick [x].`
3. **Gửi `codex` (Goldfish Review — chỉ diff, 0 chat history):** `Dùng cli_dispatch --stage review (tự lọc git diff <= 250 dòng + 40 dòng đầu .ai/PLAN.md); kiểm tra Comprehension Check, Drift so với PLAN, bug/security/edge-case và ghi vào .ai/REVIEW.md.`
4. **Gửi `claude`/`agy` (Finalize):** `Đọc .ai/REVIEW.md, sửa điểm hợp lý; nếu làm UI dùng skill unslop + mcp-playwright chụp PNG (không quay ffmpeg mặc định), chạy test PASS rồi xóa .ai/.`
