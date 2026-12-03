# Lab 19 · Phoenix · Chốt đơn tiếng Việt và xuất kho theo FEFO

Nhóm Phoenix mô phỏng việc đọc tin nhắn đặt hàng và chọn lô để xuất kho. Mô hình phải chốt số chai sau các tin nhắn sửa đơn, rồi chọn các lô còn hạn theo **FEFO** (*First Expired, First Out*), tức ưu tiên lô có hạn dùng sớm nhất. Python sinh tình huống giả lập và tự chấm câu trả lời. Nhóm đã chạy **60 tình huống, mỗi tình huống 5 lượt** và giữ **200/300 phản hồi** đạt yêu cầu.

Khôi xây environment và verifier, chạy Kaggle và bàn giao hai ZIP phản hồi. Nhân chấm và lọc hai ZIP, kiểm tra lại dataset và phân tích kết quả. [Phân công nhóm](../TEAM.md) · [Mã Python](lab19.py) · [Notebook Kaggle](generate_kaggle.ipynb) · [Dataset](dataset.json)

## 1. Một tình huống từ đầu vào đến đáp án

Khách nhắn “Cho mình 15 chai CAM”, rồi sửa “Chốt còn 11 chai CAM”. Mã SKU `CAM` xác định loại sản phẩm. Kho xuất ngày **01/03/2026** và có ba lô CAM sau.

| Lô | Số chai còn trong kho | Hạn dùng đến hết ngày |
| --- | ---: | --- |
| A | 8 | 02/03/2026 |
| B | 20 | 04/03/2026 |
| X | 30 | 28/02/2026 |

Đơn cuối là **11 chai CAM**. Lô X đã quá hạn vào ngày xuất. Trong hai lô còn hạn, A hết hạn sớm hơn, nên lấy hết 8 chai từ A rồi lấy 3 chai còn thiếu từ B. Mô hình phải trả một đối tượng JSON. Trường `order` chứa đơn cuối theo SKU, còn `picks` ghi từng dòng lấy hàng theo SKU, mã lô và số chai.

```json
{
  "order": {"CAM": 11},
  "picks": [
    {"sku": "CAM", "lot": "A", "qty": 8},
    {"sku": "CAM", "lot": "B", "qty": 3}
  ]
}
```

`reset(seed, level)` tạo ngày xuất, chuỗi tin nhắn, quy cách chai/thùng, bảng tồn theo lô và đáp án đơn hàng. Cùng seed và mức độ sẽ dựng lại cùng tình huống. Mức `easy` có một SKU trong đơn, `normal` có hai, `hard` có ba. Đơn nhiều SKU còn yêu cầu đổi thùng sang chai. Chẳng hạn, 1 thùng 6 chai và 2 chai lẻ cho tổng 8 chai. Prompt đưa dữ kiện của tình huống và mẫu định dạng JSON để mô hình trả lời. [Environment và prompt](lab19.py)

## 2. Verifier chấm gì?

`verify(task, raw_output)` trả về ba trường. `label` là `PASS` hoặc `FAIL`, `code` là mã kết quả để thống kê, và `reason` giải thích kết quả. Với phản hồi sai nhiều điểm, verifier ghi lỗi đầu tiên phát hiện theo thứ tự chấm.

| Bước | Điều kiện được kiểm tra | Mã lỗi ví dụ |
| --- | --- | --- |
| 1. Đọc JSON | Đầu ra có đúng hai trường `order` và `picks`, cấu trúc đúng và khóa duy nhất. | `json`, `schema` |
| 2. Chấm đơn cuối | Số chai là số nguyên dương. SKU và số chai phải khớp với đơn sau các tin nhắn sửa. | `quantity`, `order` |
| 3. Phát lại từng dòng lấy | `step` kiểm mã lô, SKU, hạn và số chai còn trong lô, rồi trừ tồn. Hai dòng lấy từ cùng lô được kiểm theo lượng tồn còn lại. | `unknown_lot`, `lot_sku`, `expired_lot`, `overstock` |
| 4. Cộng số chai đã lấy | Tổng theo từng SKU phải khớp đơn cuối, kể cả khi đơn có nhiều sản phẩm. | `pick_total` |
| 5. Kiểm FEFO | Với mỗi SKU, verifier cộng số chai đã lấy theo từng ngày hạn và đối chiếu với lượng phải lấy từ hạn sớm đến hạn muộn. Các lô cùng hạn có thể chia theo nhiều cách trong giới hạn tồn. | `fefo` |

Theo quy ước của lab, ngày ghi hạn là ngày cuối lô còn hợp lệ. Ví dụ, lô có hạn 01/03 đủ điều kiện để xuất ngày 01/03. Một phản hồi qua tất cả bước nhận `PASS`, mã `ok` và lý do “Đúng đơn, tổng lấy, tồn kho và FEFO.” [Verifier và hàm step](lab19.py)

## 3. Nhóm thử lách verifier thế nào?

Nhóm giữ đúng đơn 11 chai và cố tình lấy cả 11 chai từ B. B còn 20 chai và vẫn còn hạn, nên phản hồi này vượt qua bước kiểm đơn, kiểm tồn và kiểm tổng lấy.

```json
{
  "order": {"CAM": 11},
  "picks": [
    {"sku": "CAM", "lot": "B", "qty": 11}
  ]
}
```

Verifier trả **`FAIL`, mã `fefo`**. Ở ngày hạn 02/03, cần lấy 8 chai nhưng phản hồi lấy 0 chai. Ca đối chứng lấy 8 từ A và 3 từ B trả **`PASS`**. Phép kiểm theo từng ngày hạn bắt được lỗi mà phép kiểm tổng 11 chai sẽ bỏ sót.

| Ca thử bổ sung | Kết quả |
| --- | --- |
| Lấy cả 11 chai từ lô X đã quá hạn | `FAIL (expired_lot)` |
| Tách thành hai dòng lấy 6 và 5 chai từ A, lô A chỉ có 8 chai | `FAIL (overstock)` ở dòng thứ hai |
| Ghi hai khóa `CAM` trong cùng `order` | `FAIL (json)` |
| Đổi hạn của A thành đúng ngày xuất, giữ cách lấy 8 A và 3 B | `PASS` theo quy ước của lab |
| Cho A và B cùng hạn rồi thử mọi cách chia đủ 11 chai trong giới hạn tồn | Cả 9 cách đều `PASS` |

Các ca chủ động sửa câu trả lời được chạy offline trên tình huống kiểm thử. Bộ kiểm thử verifier và pipeline đạt **14/14 ca**. Các bảng kết quả dataset bên dưới chỉ đếm phản hồi sinh bằng mô hình trên Kaggle.

## 4. Sinh phản hồi, chấm rồi lọc

```mermaid
flowchart LR
    A["Sinh tình huống theo seed"] --> B["Qwen sinh phản hồi trên Kaggle"]
    B --> C["Hai ZIP cho calibration và main"]
    C --> D["pack kiểm dữ liệu đầu vào và chạy verifier"]
    D -->|"PASS"| E["kept chứa mẫu đạt"]
    D -->|"FAIL"| F["rejected chứa mẫu bị loại và lý do"]
    E --> G["dataset.json"]
    F --> G
    G --> H["audit dựng task và chấm lại"]
```

**Sinh.** Notebook chạy Qwen3.8-27B GGUF Q4_K_M bằng llama.cpp trên hai GPU T4. Nhóm chạy đợt hiệu chỉnh với 18 tình huống để quan sát độ khó và lỗi thường gặp, rồi chạy đợt chính với 42 tình huống mới. Năm lượt mỗi tình huống cho thấy mô hình có thể trả lời khác nhau trên cùng một đầu vào. Hai đợt dùng hai dải seed riêng và cùng cấu hình sinh JSON, tắt thinking, nhiệt độ 0,7 và tối đa 384 token mỗi lượt. Mỗi ZIP có `manifest.json` ghi cấu hình và số lượt, `responses.jsonl` giữ phản hồi nguyên văn, và `errors.jsonl` ghi lỗi sinh theo lượt. [Notebook](generate_kaggle.ipynb)

**Chấm.** `pack` đọc ZIP, kiểm ID, số lượt, cấu hình và prompt dựng lại. Với mỗi phản hồi nhận được, chương trình chạy verifier trên đúng tình huống và gắn `label`, `code`, `reason`. Ví dụ, một phản hồi có JSON hợp lệ nhưng chốt sai số chai nhận `FAIL (order)`.

**Lọc.** Phản hồi `PASS` vào `kept`, là tập mẫu đạt yêu cầu. Phản hồi `FAIL` vào `rejected` cùng lý do để người đọc kiểm tra mẫu bị loại và tính lại tỷ lệ giữ. `runs` ghi thông tin từng đợt và số liệu tổng hợp. Lỗi sinh và lượt thiếu được đếm riêng với số phản hồi đã chấm. [Dataset đã chấm](dataset.json)

**Xác thực lại.** `audit` đọc dataset, dựng lại task từ seed và mức, rồi chấm lại từng phản hồi bằng cùng verifier. Nó đối chiếu ID, nhãn, mã, lý do, nhóm giữ/loại và số liệu tổng hợp. Nhóm còn chạy `pack` với hai ZIP gốc và xác nhận bản dựng khớp từng byte với `src/dataset.json`.

## 5. Kết quả và mẫu bị loại

| Đợt | Tình huống × lượt | PASS | FAIL | Tỷ lệ giữ |
| --- | ---: | ---: | ---: | ---: |
| Hiệu chỉnh (`calibration`) | 18 × 5 = 90 | 55 | 35 | 61,1% |
| Đợt chính (`main`) | 42 × 5 = 210 | 145 | 65 | 69,0% |
| **Tổng** | **60 × 5 = 300** | **200** | **100** | **66,7%** |

Hai đợt nhận đủ 300 phản hồi, với **0 lỗi sinh và 0 lượt thiếu**. Có 11/18 tình huống hiệu chỉnh và 19/42 tình huống đợt chính cho cả PASS lẫn FAIL qua năm lượt. Trong 100 mẫu bị loại, lỗi đầu tiên gồm **54 sai đơn, 25 lấy lô quá hạn, 20 sai FEFO và 1 sai JSON**.

Ở đợt chính, mức dễ giữ 66/70 (94,3%), mức thường giữ 51/70 (72,9%) và mức khó giữ 28/70 (40,0%). Sai đơn là lỗi nhiều nhất ở mức khó, xuất hiện ở 32 trong 42 mẫu `hard` bị loại.

| ID trong dataset | Mã lỗi | Vì sao bị loại |
| --- | --- | --- |
| `main-10001-1` | `order` | Mô hình ghi 14 chai NHO. Khách đặt 1 thùng 6 chai và 2 chai lẻ, tổng cộng 8 chai. |
| `main-10004-1` | `expired_lot` | Phản hồi lấy 19 chai từ `NHO-4`, có hạn 08/08 trong khi ngày xuất là 10/08. |
| `calibration-3001-1` | `fefo` | Phản hồi lấy 25 chai từ `CHANH-2` và bỏ qua 2 chai hợp lệ ở `CHANH-1` có hạn sớm hơn. |
| `main-10022-3` | `json` | Phản hồi dừng giữa một chuỗi trong danh sách `picks`, khiến JSON chưa hoàn chỉnh. |

## 6. Tự kiểm tra hoặc sinh dataset mới

### Chấm lại dataset có sẵn

Mở terminal ở thư mục gốc của repo và chạy lệnh sau bằng Python 3. Chương trình đọc trực tiếp `src/dataset.json` và chỉ dùng thư viện chuẩn của Python.

```powershell
python -B src/lab19.py audit src/dataset.json --diagnose-json
```

Kết quả của bản nộp có `"audit": "PASS"`. Trong `runs`, mục `calibration` có `kept: 55` và `rejected: 35`, còn `main` có `kept: 145` và `rejected: 65`. Cờ `--diagnose-json` bổ sung chẩn đoán cho phản hồi lỗi JSON được bọc trong khối Markdown.

### Sinh phản hồi mới trên Kaggle

1. Nhập notebook vào Kaggle, thêm `src/lab19.py` làm Input, bật **GPU T4 x2** và **Internet**.
2. Giữ `CHECKPOINT_ZIP = None` cho hai đợt mới. Chọn `PHASE = "calibration"`, chạy **Run All** và tải `lab19-calibration-90.zip` từ `/kaggle/working/`.
3. Trong cùng phiên, đổi `PHASE = "main"`, chạy **Run All** và tải `lab19-main-210.zip`. [Notebook Kaggle](generate_kaggle.ipynb)

Ví dụ sau dùng hai ZIP đặt cạnh README ở thư mục gốc của repo. Khi lưu ZIP ở chỗ khác, thay bằng đường dẫn thực tế. `pack` ghi kết quả vào `dataset-rebuilt.json` và kiểm lại file đó. Số liệu ở mục 5 mô tả hai lần chạy gốc của nhóm.

```powershell
python -B src/lab19.py pack dataset-rebuilt.json lab19-calibration-90.zip lab19-main-210.zip
```

## 7. Giới hạn

Tin nhắn tiếng Việt được sinh theo mẫu, và kho giả lập luôn có đủ hàng hợp lệ để hoàn thành đơn. Các kết quả trên mô tả đúng phạm vi này. Hội thoại tự do và tình huống thiếu hàng cần thêm dữ liệu kiểm thử. Verifier hiện kiểm hạn tại **ngày xuất**. Nếu cần bảo đảm hàng còn hạn khi khách nhận, cần thêm ngày giao hoặc thời hạn sử dụng tối thiểu sau khi giao vào dữ kiện và luật chấm.

Nhóm dùng Codex để hỗ trợ viết code, kiểm thử và tổng hợp số liệu. [Model Qwen3.8-27B](https://huggingface.co/Qwen/Qwen3.8-27B) · [Bản GGUF Apache-2.0](https://huggingface.co/ggml-org/Qwen3.8-27B-GGUF/commit/04022f64f79dd60cc01a1916a0021683f6bf5a06)
