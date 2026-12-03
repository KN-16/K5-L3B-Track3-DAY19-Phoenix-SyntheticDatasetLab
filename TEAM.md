# Team

LAB 19 · Dataset từ environment của bạn. Nhóm 1–3 người · 105 phút trong buổi · nộp 12:45–13:00.

Hai phần: **environment** (task + verifier) và **dataset** (sinh → chấm → lọc). Nộp ba thứ: code, dataset, README một trang. Cách chấm: [RUBRIC.md](RUBRIC.md).

## Thông tin nhóm

- Tên nhóm (`TenNhom`, không dấu, không khoảng trắng): Phoenix
- Lớp: `L3A` / `L3B` — **`L3B`**
- Nơi nộp (repo, notebook hoặc thư mục; hình thức tự do, miễn người khác mở ra và hiểu được): [Báo cáo Lab 19](src/README.md)
- Task nhóm chọn: Đọc tin nhắn đặt hàng tiếng Việt, chốt số chai theo SKU và lấy hàng theo hạn dùng gần nhất (FEFO).

## Thành viên

Họ tên đầy đủ và MSSV của mọi thành viên. Nhóm một người chỉ điền dòng 1; nhóm hai người để trống dòng 3.

Vai do nhóm tự chia theo hai phần của lab:

- **Environment:** task, `reset` / action / `step`, chỗ model làm việc.
- **Verifier:** code trả PASS hoặc FAIL kèm lý do, và một ca đã thử lừa verifier (kết quả, và cách vá nếu lách được).
- **Dataset và README:** số lượt sinh, số giữ, vài mẫu bị loại kèm lý do, giới hạn còn thiếu.

| STT | Họ và tên | MSSV | Vai |
| --: | --------- | ---- | --- |
|   1 | Lê Nguyễn Anh Khôi | 2A202603755 | Environment, verifier và chạy hai đợt sinh trên Kaggle. Bàn giao ZIP và kết quả hiệu chỉnh |
|   2 | Lê Nguyễn Anh Nhân | 2A202603838 | Chấm và audit hai ZIP, phân tích đợt chính, viết báo cáo cuối |
|   3 |           |      |     |

## Cá nhân

## LeNguyenAnhKhoi-2A202603755

### Phần việc phụ trách

Tôi phụ trách environment và verifier cho bài toán đọc đơn hàng tiếng Việt và xuất kho theo FEFO. Tôi chạy Qwen3.8-27B trên Kaggle T4 x2 để sinh phản hồi cho hai đợt `calibration` và `main`. [Environment và verifier](src/lab19.py) · [Notebook](src/generate_kaggle.ipynb)

### Đóng góp cụ thể

- Environment tạo đơn có tin nhắn sửa số lượng, quy cách thùng–chai và tồn kho theo lô. Verifier kiểm tra JSON, đơn cuối, số lượng lấy theo SKU, tồn kho, hạn dùng và việc ưu tiên lô hợp lệ hết hạn sớm nhất.
- Ca thử lừa verifier giữ đúng tổng đơn 11 chai nhưng lấy cả 11 từ lô B, dù lô A còn 8 chai và hết hạn sớm hơn. Verifier trả FAIL với mã `fefo`. Phương án lấy 8 chai từ A và 3 chai từ B trả PASS.
- Hai đợt thu đủ 300 phản hồi trên 60 task, mỗi task chạy năm lượt. `calibration` giữ 55, loại 35. `main` giữ 145, loại 65. Trong 100 phản hồi bị loại, 54 sai đơn, 25 lấy lô hết hạn, 20 sai FEFO và 1 sai JSON. Hai đợt dùng cùng cấu hình trên các nhóm task khác nhau.
- Tôi dùng Codex để kiểm thử verifier và tổng hợp số liệu từ kết quả audit.

### Bằng chứng

Hai ZIP chạy trên Kaggle là `lab19-calibration-90.zip` và `lab19-main-210.zip`. Lệnh sau tái dựng task và chấm lại các phản hồi trong dataset đã ghi nhãn. Kết quả audit là 200 PASS, 100 FAIL, 0 lỗi sinh và 0 lượt thiếu. [Dataset đã chấm](src/dataset.json) · [Báo cáo nhóm](src/README.md)

```powershell
.\.venv\Scripts\python.exe -B src/lab19.py audit src/dataset.json --diagnose-json
```
