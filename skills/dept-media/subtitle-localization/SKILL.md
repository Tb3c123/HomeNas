---
name: subtitle-localization
description: Translate and localize subtitles (.srt/.ass/.ssa/.vtt) using VideoLingo 3-step (Faithful -> Reflect -> Adapt), llm-subtrans Glossary/Batch Context, and Subtitle Edit CPS/line-length QA.
---

# Subtitle Localization (`dept-media` — Elena)

> Hợp nhất pattern từ 3 nguồn OSS: **VideoLingo** (Apache-2.0, quy trình 3 bước Netflix), **llm-subtrans** (MIT, Batch Context + Summary + Glossary) và **Subtitle Edit** (MIT, tiêu chuẩn CPS/độ dài dòng). **Không cài full GUI/ASR/TTS trên NAS N200.**

## 1. Khi nào dùng
- Dùng làm nhánh dự phòng của `sub-first-download` khi phim/tập **không có Sub Việt chuẩn** trên Bazarr/SubDL/OpenSubtitles (đã có sub gốc `.srt`/`.ass`/`.ssa`/`.vtt`).
- File rất dài (hàng nghìn dòng): ưu tiên chạy **`llm-subtrans` CLI on-demand** trên máy ngoài hoặc tách lô qua script, không nhồi toàn bộ file vào 1 lượt chat.

## 2. Bước 0 — Khóa Ngữ Cảnh & Thuật Ngữ (llm-subtrans Pattern)
Trước khi dịch lô đầu tiên, tạo bảng **Glossary & Tone Sheet** gọn (`<= 25` dòng):
- **Tóm tắt cốt truyện (Summary):** 2–4 dòng bối cảnh, thể loại (hài, chính kịch, cổ trang, sci-fi...).
- **Bảng Xưng Hô (Pronoun Lock):** Ai gọi ai là gì (`A -> B: anh/em`, `sếp/tôi`, `chú/cháu`...), giữ **nhất quán xuyên suốt mọi lô**.
- **Thuật ngữ / Tên riêng:** Giữ nguyên hoặc dịch thống nhất 100%.
- **Batch Context:** Khi dịch lô `N` (gợi ý 30–60 cue/lô), luôn gửi kèm **3–5 cue cuối đã dịch của lô `N-1`** + Summary + Glossary.

## 3. Quy Trình Dịch 3 Bước (VideoLingo Netflix-Level)
1. **Faithful (Dịch sát nghĩa):** Dịch đúng nội dung gốc, giữ **đủ số thứ tự cue, timestamp và thẻ định dạng** (`<i>`, `{\an8}`, `\N` của `.ass`/`.ssa`).
2. **Reflect (Phản biện tự kiểm):** Soi từng câu dịch theo 4 tiêu chí:
   - Có sai nghĩa, lệch sắc thái hay sai ngôi xưng hô so với Glossary không?
   - Có câu nào "mùi máy dịch" (bị động cứng, lặp chủ ngữ, dịch từng chữ) không?
   - Có vượt quá độ dài hiển thị hoặc làm gãy nhịp thoại không?
   - Có vô tình sửa timestamp hoặc làm mất tag `.ass`/`.srt` không?
3. **Adapt (Bản địa hóa tự nhiên):** Viết lại ngắn gọn, giàu nhịp điệu khẩu ngữ tiếng Việt theo đúng thể loại phim, ưu tiên đọc nhanh vừa khung hình.

## 4. Bước Kiểm Định QA Định Lượng (Subtitle Edit Profile — 0-Token)
Mục tiêu mặc định (profile Netflix/Việt hóa dễ đọc):
- **CPS (Characters Per Second):** Tối ưu `<= 17` ký tự/giây, **trần cứng `<= 20`** ký tự/giây.
- **Độ dài dòng:** Tối đa `42` ký tự/dòng, tối đa `2` dòng/cue.
- **Ngắt dòng:** Ưu tiên ngắt sau dấu câu, liên từ, cụm danh/động từ; **cấm** tách rời giới từ/từ ghép.
- **Thời lượng cue:** Tối thiểu `833 ms`, tối đa `7000 ms`.

Chạy kiểm tra tự động (stdlib thuần, 0-token):
```bash
PYTHONDONTWRITEBYTECODE=1 python3 skills/dept-media/subtitle-localization/scripts/check_sub_qa.py <path/to/sub.vi.srt>
```
- Nếu còn lỗi `CPS_HIGH`, `LINE_TOO_LONG`, `TOO_MANY_LINES`, `BAD_DURATION` hoặc `TIME_ORDER`: sửa gọn lại đúng các cue bị báo rồi chạy lại đến khi `errors == 0` (hoặc ghi chú rõ các cue không thể rút ngắn hơn).
