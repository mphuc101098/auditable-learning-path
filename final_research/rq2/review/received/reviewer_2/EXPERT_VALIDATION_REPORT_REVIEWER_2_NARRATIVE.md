# Báo cáo nhận xét Reviewer 2

Status: **QUALITATIVE NARRATIVE ONLY - ROW-LEVEL FORMS REQUIRED**

Source: Nội dung Reviewer 2 do người nghiên cứu cung cấp ngày 2026-08-27.

## Metadata còn thiếu

Báo cáo hiện chưa cung cấp các trường bắt buộc sau:

- `reviewer_id`
- `expertise`
- `years_experience`
- `review_date`
- `independence_statement`
- `conflict_disclosure`

Do chưa có hai CSV cấp dòng, nội dung này chưa được dùng để tính raw agreement,
Cohen's kappa hoặc adjudication.

## 1. Ngân hàng câu hỏi 150 câu

Các cụm câu hỏi lặp hoặc near-duplicate đáng chú ý có pattern chung là cùng
một stem được lặp lại 2-4 lần với thứ tự đáp án xáo trộn, có thể là item cloning
cho spaced repetition. Các ví dụ được nêu:

- Q001/Q004: vị trí `<head>`.
- Q011/Q014: input email.
- Q016/Q020: thuộc tính `alt`.
- Q040/Q041/Q045: `justify-content: space-between`.
- Q059/Q061/Q062: `!important`.
- Q083/Q084: `continue`.
- Q098/Q100/Q101: `finally`.
- Q128/Q129/Q132: thứ tự `console.log`.
- Q133/Q136/Q137: `Promise.all`.
- Q140/Q141/Q143: `await` song song.

Q105 và Q106 được nhận xét là giống hệt nhau, kể cả thứ tự bốn đáp án. Cần xác
nhận đây là chủ đích của item pool hay lỗi trùng lặp ngoài ý muốn.

`difficulty_rating` cần được xem xét ở các item clone có cùng stem và đáp án
đúng nhưng difficulty gốc khác nhau. Ví dụ Q040 (`easy`), Q041 (`medium`) và
Q045 (`hard`) cùng kiểm tra `justify-content: space-between`. Reviewer đề nghị
làm rõ độ khó được gán theo bản thân câu hỏi hay theo vị trí/ngữ cảnh sequence.

Reviewer không phát hiện lỗi kỹ thuật rõ ràng trong `keyed_answer` khi rà soát
bề mặt, bao gồm box model Q030, specificity Q058, closures Q085/Q086 và event
loop Q124/Q125/Q128. Đây không thay thế đánh giá `technical_correctness` cấp
dòng cho toàn bộ 150 câu.

## 2. Knowledge graph

Số dòng được xác nhận khớp README: 32 quan hệ `prerequisite` và 3 quan hệ
`supports`.

Các điểm cần xem xét:

- P015 đặt C12 (Specificity & cascade) thành prerequisite của C08 (Display &
  positioning). Reviewer lưu ý nhiều giáo trình dạy display/positioning trước
  specificity và đề nghị cân nhắc `Partially / Context-dependent` thay vì
  `Yes`, hoặc xác nhận lại hướng giảng dạy thực tế.
- Rationale P031 gọi async/await là "experimental pattern". Async/await là cú
  pháp chuẩn ổn định; câu chữ nên được sửa nếu xuất hiện trong tài liệu.
- C04 (Accessibility basics) chỉ là node đích của P005/P006 và không có cạnh đi
  ra. Đây không phải lỗi hiện tại nhưng cần lưu ý nếu graph mở rộng sang testing
  hoặc ARIA nâng cao.

## 3. Trạng thái sử dụng

Nội dung trên được lưu làm bằng chứng định tính và danh sách điểm cần thẩm định.
Để hoàn tất Reviewer 2, chuyên gia vẫn phải trả lại:

1. `historical_pack_reviewer_2.csv` với đủ 150 quyết định cấp dòng.
2. `graph_reviewer_2.csv` với đủ 35 quyết định và confidence.

Không suy diễn các dòng không được nêu thành `Correct`, `Clear`, `Yes` hoặc bất
kỳ rating nào khác.
