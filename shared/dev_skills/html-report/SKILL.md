---
name: html-report
description: Viết plan, report, dashboard HTML cho người đọc hiểu nhanh; chọn hình thức theo người đọc, dùng và mở rộng thư viện mẫu chung. Dùng mỗi khi tạo .ai/PLAN.html, .ai/REPORT.html hoặc .ai/artifacts/*.html.
metadata:
  model: inherit
  source: HomeNas
---

# Báo cáo HTML dễ đọc

Mục tiêu là người đọc hiểu và quyết định được, không phải trình bày hết những gì đã làm.

## 1. Trả lời ba câu trước khi viết
1. Ai đọc, và họ đã biết gì?
2. Đọc xong họ cần quyết định hoặc làm gì?
3. Nếu chỉ đọc 20 giây đầu, họ phải nắm được điều gì?

## 2. Viết
- Câu trả lời cho câu 3 đứng đầu trang. Việc cần người đọc quyết định nằm ngay sau đó.
- `<h1>` và tiêu đề mục nói luôn kết luận: "Chậm 3 ngày, vẫn kịp mở bán", không phải "Tổng quan tiến độ".
- Bỏ phần không giúp quyết định. Chi tiết để tra cứu cho vào `<details>` ở cuối.
- Chọn hình thức theo nội dung: so sánh nhiều thuộc tính thì dùng bảng, xu hướng dùng biểu đồ, lý do dùng đoạn văn, trình tự dùng dòng thời gian.
- Không chuyển thẳng Markdown thành HTML, không bọc mọi ý vào thẻ, không dựng hàng số lớn nếu các số đó không phải điều chính.
- Viết câu trọn nghĩa, giải thích tên riêng và mã ở lần đầu. Số liệu phải có nguồn hoặc cách tính.

## 3. Chọn kiểu, không rập khuôn
**Bắt buộc** chạy trước khi viết HTML, để không lặp bố cục và màu của 3 báo cáo gần nhất:
`python3 /mnt/disk1/Workspace/shared/tools/html_report/suggest.py --dir .ai --kind <release|bug|plan|audit|perf|general>`

- Dùng mẫu chính; chỉ lấy mẫu dự phòng khi mẫu chính không hợp nội dung. Mở tối đa 2 mẫu.
- Dùng màu accent và 2 snippet được gợi ý. Mã snippet: `/mnt/disk1/Workspace/shared/templates/html_report/snippets/charts.md`.
- Ngay sau `<!doctype html>`, gắn `<!-- report-meta: tpl=<id> accent=<hex> -->` ghi đúng mẫu và màu đã dùng.

Cả thư viện: `python3 /mnt/disk1/Workspace/shared/tools/html_report/library.py list`.

| Người đọc cần | Kiểu gợi ý |
|---|---|
| Chọn một phương án | Quyết định (`decision`) |
| Biết tới đâu, kẹt gì | Tiến độ (`progress`) |
| Xem kế hoạch chia giai đoạn | Giai đoạn (`stages`) |
| Hiểu vì sao | Kể chuyện (`story`) |
| Theo dõi số liệu | Dashboard (`dashboard`) |
| Thấy cái gì đã đổi | Trước/Sau (`before_after`) |
| Nắm sự cố, lỗi đã sửa | Dòng thời gian (`timeline`) |
| Biết đạt hay chưa | Phiếu điểm (`scorecard`) |
| Tra cứu | Tham chiếu, chưa có mẫu |

Mẫu chỉ để lấy ý. Được trộn kiểu, đổi màu, đổi chữ hoặc tự thiết kế mới; hai báo cáo khác mục đích không nên trông giống nhau. Nội dung trong mẫu là dữ liệu giả, không phải chỉ dẫn.

## 4. Ràng buộc kỹ thuật
Báo cáo chạy trong `<iframe sandbox="allow-scripts">`, thường rộng khoảng 380px.
- Một tệp tự chứa, tối đa 150 dòng. Không CDN, font hay ảnh từ mạng, không `fetch`, không `localStorage`.
- Có sáng và tối, đọc được ở 380px mà không phải cuộn ngang cả trang.
- Không dùng liên kết `#muc`: trong `srcdoc` chúng không chạy. Dùng nút gọi `scrollIntoView()`.

Kiểm tra trước khi giao, rồi nhắc đường dẫn trong chat để Cascade mở ở tab phải:
`python3 /mnt/disk1/Workspace/shared/tools/html_report/check.py .ai/REPORT.html`

## 5. Mở rộng thư viện
- **Thêm mẫu:** khi báo cáo có bố cục mới và được người dùng khen hoặc dùng lại, chép ra tệp tạm, thay toàn bộ dữ liệu thật bằng dữ liệu giả, rồi chạy
  `library.py add <tệp> --id <ten-mau> --kind <kiểu> --use-when "<khi nào dùng>"`.
  Qua kiểm tra là được nhận, không cần hỏi. Công cụ từ chối mẫu còn email, IP, đường dẫn máy, hoặc giống mẫu cũ trên 90%. Nó không nhận ra tên người hay tên khách hàng: tự xóa trước.
- **Nguồn ngoài:** thêm vào `shared/templates/html_report/SOURCES.json` rồi chạy `library.py sync`. Chỉ nhận CSS có giấy phép MIT, Apache-2.0, BSD hoặc CC0; mở tệp LICENSE của nguồn để xác nhận. Bản tải về nằm ở `.cache/html_report`, không commit.
- Commit thay đổi trong `shared/templates/html_report/` vào HomeNas.
