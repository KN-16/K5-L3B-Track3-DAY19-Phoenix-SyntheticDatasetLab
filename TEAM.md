# Team

## Thông tin nhóm

- Tên nhóm (`TenNhom`, không dấu, không khoảng trắng): Phoenix
- Lớp: `L3A` / `L3B` : **`L3B`**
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

## Cá nhân

## LeNguyenAnhKhoi-2A202603755

### Phần việc phụ trách

Tôi phụ trách environment và verifier cho bài toán đọc đơn hàng tiếng Việt và xuất kho theo FEFO. Tôi chạy Qwen3.8-27B trên Kaggle T4 x2 để sinh phản hồi cho hai đợt `calibration` và `main`.

### Đóng góp cụ thể

- Environment tạo đơn có tin nhắn sửa số lượng, quy cách thùng–chai và tồn kho theo lô. Verifier kiểm tra JSON, đơn cuối, số lượng lấy theo SKU, tồn kho, hạn dùng và việc ưu tiên lô hợp lệ hết hạn sớm nhất.
- Ca thử lừa verifier giữ đúng tổng đơn 11 chai nhưng lấy cả 11 từ lô B, dù lô A còn 8 chai và hết hạn sớm hơn. Verifier trả FAIL với mã `fefo`. Phương án lấy 8 chai từ A và 3 chai từ B trả PASS.
- Hai đợt thu đủ 300 phản hồi trên 60 task, mỗi task chạy năm lượt. Tôi kiểm đợt hiệu chỉnh và bàn giao kết quả 55 PASS, 35 FAIL cùng hai ZIP phản hồi gốc. Hai đợt dùng cùng cấu hình trên các nhóm task khác nhau.
- Tôi dùng Codex để hỗ trợ code/ hiệu chỉnh sinh data.

### Bằng chứng

Commit `3f45090` chứa environment, verifier và notebook. Hai ZIP đầu ra từ Kaggle được bàn giao cho Nhân là `lab19-calibration-90.zip` và `lab19-main-210.zip`. [Environment và verifier](src/lab19.py) · [Notebook Kaggle](src/generate_kaggle.ipynb)

## LeNguyenAnhNhan-2A202603838

### Phần việc phụ trách

Tôi phụ trách chấm, lọc và xác thực lại dataset từ hai ZIP bàn giao của Khôi, phân tích đợt chính và hoàn thiện báo cáo nộp nhóm.

### Đóng góp cụ thể

- Tôi chấm hai ZIP, giữ mẫu PASS trong `kept` và ghi mẫu FAIL vào `rejected` cùng lý do. Dataset dựng lại khớp từng byte với `src/dataset.json`. Audit xác nhận 200 mẫu giữ, 100 mẫu loại, 0 lỗi sinh và 0 lượt thiếu. Tôi kiểm tra thêm hai trường hợp sửa nhãn và lý do loại trên bản sao. Audit phát hiện đúng mẫu bị sửa ở cả hai ca.
- Tôi đối chiếu đợt chính theo mức độ khó và mã lỗi. Đợt này giữ 145/210 phản hồi. Sai đơn chiếm 43/65 mẫu bị loại, gồm 32 mẫu ở mức hard. Ví dụ `main-10001-1` ghi 14 chai NHO cho đơn 1 thùng và 2 chai, trong khi quy cách 6 chai/thùng cho kết quả 8 chai.
- Tôi dùng Codex để đối chiếu số liệu và hoàn thiện báo cáo.

### Bằng chứng

Báo cáo ghi kết quả thử lách verifier, bảng phân tích và lệnh dựng lại từ ZIP gốc. Lệnh dưới đây kiểm lại nhãn và số liệu từ file nộp. [Dataset đã chấm](src/dataset.json) · [Báo cáo nhóm](src/README.md)

```powershell
python -B src/lab19.py audit src/dataset.json --diagnose-json
```
