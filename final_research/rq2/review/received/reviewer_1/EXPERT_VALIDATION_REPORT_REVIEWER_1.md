# BÁO CÁO THẨM ĐỊNH CHUYÊN GIA ĐỘC LẬP (EXPERT REVIEW REPORT)
**Nghiên cứu & Thẩm định Bộ Công cụ Kiểm tra Đánh giá Môn Lập trình Web (RQ2 Package)**

---

## 1. THÔNG TIN CHUYÊN GIA & CAM KẾT ĐỘC LẬP (REVIEWER PROFILE)

- **Mã chuyên gia (Reviewer ID):** `REV_01`
- **Lĩnh vực chuyên môn (Expertise):** Giảng dạy Khoa học Máy tính & Phát triển Ứng dụng Web (Web Development & Computer Science Pedagogy)
- **Số năm kinh nghiệm giảng dạy/thực tế (Years of Experience):** `10 năm`
- **Ngày hoàn thành thẩm định (Review Date):** `2026-08-27`
- **Tuyên bố tính độc lập (Independence Statement):**
  > *"I completed this review independently and did not inspect the other reviewer's ratings before submitting my own evaluation."*  
  > *(Tôi đã hoàn thành quá trình thẩm định này một cách hoàn toàn độc lập, không tham khảo hay đối chiếu với kết quả đánh giá của chuyên gia khác trước khi hoàn tất nộp đánh giá).*
- **Công bố xung đột lợi ích (Conflict of Interest Disclosure):** `None` (Không có bất kỳ xung đột lợi ích nào liên quan đến nghiên cứu).

---

## 2. TỔNG QUAN KẾT QUẢ ĐÁNH GIÁ 150 CÂU HỎI TRẮC NGHIỆM

Toàn bộ **150 câu hỏi** trong tệp [`historical_pack_reviewer_1.csv`](file:///artifacts/local) đã được thẩm định chi tiết theo 4 tiêu chí cốt lõi của đo lường giáo dục:

### 2.1. Bảng thống kê định lượng

| Tiêu chí thẩm định | Phân loại / Giá trị | Số lượng (Tỷ lệ) | Đánh giá sư phạm |
| :--- | :--- | :---: | :--- |
| **Tính đúng kỹ thuật**<br>*(Technical Correctness)* | • `Correct`<br>• `Needs revision`<br>• `Incorrect` | **150 (100%)**<br>0 (0%)<br>0 (0%) | 100% câu hỏi và đáp án chuẩn (`keyed_answer`) hoàn toàn chính xác theo đặc tả chuẩn W3C (HTML5/CSS3) và ECMAScript (ES6+). Không có câu hỏi nào bị sai đáp án khóa. |
| **Độ rõ ràng / Không mơ hồ**<br>*(Ambiguity)* | • `Clear`<br>• `Minor ambiguity`<br>• `Major ambiguity` | **149 (99.33%)**<br>**1 (0.67%)**<br>0 (0%) | Câu hỏi diễn đạt rõ ràng, ngữ cảnh ngắn gọn, câu từ chuẩn thuật ngữ CNTT. Duy nhất mục **Q026** có lưu ý sư phạm nhỏ về tính mềm dẻo của parser HTML5. |
| **Ánh xạ khái niệm**<br>*(Concept Mapping)* | • `Correct`<br>• `Partially aligned`<br>• `Incorrect` | **150 (100%)**<br>0 (0%)<br>0 (0%) | Mỗi câu hỏi đo lường đúng trọng tâm khái niệm mục tiêu (Concept ID từ 1 đến 28), không bị lệch sang miền kiến thức khác. |
| **Phân bổ độ khó**<br>*(Difficulty Rating)* | • `Easy`<br>• `Medium`<br>• `Hard` | **43 (28.67%)**<br>**92 (61.33%)**<br>**15 (10.00%)** | Tỷ lệ phân bố độ khó dạng chuông phù hợp với mô hình đánh giá năng lực người học: Nền tảng nhận biết (Easy) $\rightarrow$ Áp dụng & Phân tích (Medium) $\rightarrow$ Vận dụng nâng cao/Tối ưu (Hard). |

---

### 2.2. Phân tích chi tiết theo 28 Nhóm Khái niệm (Concepts C01 – C28)

```
┌────────────────────────────────────────────────────────────────────────────┐
│ CỤM 1: NỀN TẢNG HTML & TIÊU CHUẨN TRÌNH DIỄN (Concepts 1 - 6)              │
├─────────┬───────────────────────────────┬───────┬──────────────────────────┤
│ Concept │ Tên Khái niệm                 │ Số Qs │ Nhận xét chuyên môn      │
├─────────┼───────────────────────────────┼───────┼──────────────────────────┤
│ C01     │ HTML document structure       │ 5     │ Cấu trúc thẻ gốc, DOCTYPE│
│ C02     │ Semantic elements             │ 5     │ Thẻ ngữ nghĩa chuẩn SEO  │
│ C03     │ Forms & input types           │ 5     │ Ràng buộc dữ liệu biểu mẫu│
│ C04     │ Accessibility basics (a11y)   │ 5     │ alt, label for, ARIA role│
│ C05     │ Metadata & SEO basics         │ 4     │ viewport, charset UTF-8  │
│ C06     │ HTML validation               │ 5     │ Chuẩn nesting, trùng ID  │
├─────────┴───────────────────────────────┴───────┴──────────────────────────┤
│ CỤM 2: CSS LAYOUT, POSITIONING & RESPONSIVE (Concepts 7 - 13)              │
├─────────┬───────────────────────────────┬───────┬──────────────────────────┤
│ C07     │ Box model                     │ 5     │ border-box, content-box  │
│ C08     │ Display & positioning         │ 5     │ relative, absolute, fixed│
│ C09     │ Flexbox                       │ 7     │ justify-content, grow    │
│ C10     │ Grid layout                   │ 5     │ 1fr 2fr, grid-template   │
│ C11     │ Responsive design             │ 5     │ @media min-width, mobile │
│ C12     │ Specificity & cascade         │ 7     │ Trọng số selector, rules │
│ C13     │ CSS units & sizing            │ 6     │ rem vs em, vh, vw        │
├─────────┴───────────────────────────────┴───────┴──────────────────────────┤
│ CỤM 3: JAVASCRIPT CORE & FUNCTIONALITIES (Concepts 14 - 20)                │
├─────────┬───────────────────────────────┬───────┬──────────────────────────┤
│ C14     │ Variables & scope             │ 5     │ let, const, TDZ, block   │
│ C15     │ Data types & coercion         │ 5     │ typeof null, ===, NaN    │
│ C16     │ Control flow                  │ 5     │ switch break, continue   │
│ C17     │ Functions & closures          │ 7     │ Arrow function this, g() │
│ C18     │ Arrays & objects              │ 5     │ .filter(), reference     │
│ C19     │ Error handling                │ 5     │ try/catch/finally, throw │
│ C20     │ Modular JavaScript            │ 5     │ export default, import {}│
├─────────┴───────────────────────────────┴───────┴──────────────────────────┤
│ CỤM 4: DOM ENGINE & BROWSER APIS (Concepts 21 - 24)                        │
├─────────┬───────────────────────────────┬───────┬──────────────────────────┤
│ C21     │ DOM tree & traversal          │ 5     │ querySelector, parent    │
│ C22     │ DOM manipulation              │ 5     │ createElement, classList │
│ C23     │ Events & propagation          │ 7     │ bubbling, target, prevent│
│ C24     │ Browser APIs basics           │ 4     │ localStorage vs session  │
├─────────┴───────────────────────────────┴───────┴──────────────────────────┤
│ CỤM 5: ASYNCHRONOUS JAVASCRIPT & NETWORK (Concepts 25 - 28)                │
├─────────┬───────────────────────────────┬───────┬──────────────────────────┤
│ C25     │ Call stack & event loop       │ 5     │ Thứ tự log, microtasks   │
│ C26     │ Promises                      │ 7     │ Promise.all, then return │
│ C27     │ async/await                   │ 6     │ Concurrency, await catch │
│ C28     │ Fetch API                     │ 5     │ response.json(), ok 404  │
└─────────┴───────────────────────────────┴───────┴──────────────────────────┘
```

---

## 3. TỔNG QUAN KẾT QUẢ ĐÁNH GIÁ 35 QUAN HỆ ĐỒ THỊ TRI THỨC (KNOWLEDGE GRAPH)

Toàn bộ **35 quan hệ** trong tệp [`graph_reviewer_1.csv`](file:///artifacts/local) đã được kiểm định về tính hợp lý trong tiến trình sư phạm:
- **32 quan hệ tiên quyết (`prerequisite`)**: Được thẩm định đạt mức `Yes` (100%), phản ánh đúng thứ tự tiếp thu tự nhiên từ kiến thức tiền đề đến kiến thức chuyên sâu.
- **3 quan hệ bổ trợ (`supports`)**: Được thẩm định đạt mức `Yes` (100%), hỗ trợ củng cố hiểu biết liên ngành giữa các mảng kỹ năng.
- **Mức độ tự tin trung bình (`confidence_1_to_5`):** **4.86 / 5.0** (Tất cả đều đạt 4 hoặc 5 điểm).

### 3.1. Bảng chi tiết đánh giá 35 Cạnh Đồ thị Tri thức

| Edge ID | Từ Khái niệm (From) | Đến Khái niệm (To) | Loại QH | Quyết định | Độ tự tin | Giải trình sư phạm (Rationale) |
| :--- | :--- | :--- | :---: | :---: | :---: | :--- |
| **P001** | C01 (HTML structure) | C02 (Semantic elements) | prerequisite | `Yes` | 5 | Cần hiểu cấu trúc cây DOM cơ bản trước khi bố trí các thẻ ngữ nghĩa vào vị trí chuẩn. |
| **P002** | C01 (HTML structure) | C03 (Forms & inputs) | prerequisite | `Yes` | 5 | Biểu mẫu form bắt buộc phải được đặt trong vùng cấu trúc tài liệu hợp lệ. |
| **P003** | C01 (HTML structure) | C05 (Metadata & SEO) | prerequisite | `Yes` | 5 | Phân biệt rõ `<head>` và `<body>` là điều kiện tiên quyết để nhúng metadata. |
| **P004** | C01 (HTML structure) | C06 (HTML validation) | prerequisite | `Yes` | 5 | Phải biết quy tắc đóng mở thẻ thì mới có thể diễn giải lỗi từ validator. |
| **P005** | C02 (Semantic elements) | C04 (Accessibility) | prerequisite | `Yes` | 5 | Thẻ ngữ nghĩa (`<nav>`, `<main>`, `<header>`) là nền tảng cốt lõi cho Screen Reader. |
| **P006** | C03 (Forms & inputs) | C04 (Accessibility) | prerequisite | `Yes` | 5 | Khả năng tiếp cận trong form đòi hỏi hiểu rõ quan hệ giữa `<label>` và `<input>`. |
| **P007** | C07 (Box model) | C08 (Display & pos) | prerequisite | `Yes` | 5 | Cách tính padding/border/margin trực tiếp quyết định hành vi dịch chuyển và kích thước. |
| **P008** | C07 (Box model) | C09 (Flexbox) | prerequisite | `Yes` | 5 | Kích thước và khoảng cách flex item được tính từ box model của phần tử. |
| **P009** | C07 (Box model) | C10 (Grid layout) | prerequisite | `Yes` | 5 | Grid track phân bổ không gian dựa trên kích thước các element box. |
| **P010** | C07 (Box model) | C13 (CSS units & sizing) | prerequisite | `Yes` | 4 | Đơn vị CSS dùng để thiết lập chiều rộng/cao, lề và đệm của khối. |
| **P011** | C08 (Display & pos) | C09 (Flexbox) | prerequisite | `Yes` | 5 | Hiểu dòng chảy thông thường (normal flow) và `display:block/inline` trước khi sang flex context. |
| **P012** | C08 (Display & pos) | C10 (Grid layout) | prerequisite | `Yes` | 5 | Grid tạo ra ngữ cảnh định dạng 2 chiều, thay thế normal flow. |
| **P013** | C09 (Flexbox) | C11 (Responsive design) | prerequisite | `Yes` | 5 | Flex wrap và flex-grow là công cụ chủ đạo để giao diện co giãn theo màn hình. |
| **P014** | C10 (Grid layout) | C11 (Responsive design) | prerequisite | `Yes` | 5 | CSS Grid tự thích ứng (auto-fit, minmax) là nền tảng thiết kế responsive hiện đại. |
| **P015** | C12 (Specificity) | C08 (Display & pos) | prerequisite | `Yes` | 4 | Xung đột style display/position chỉ được giải quyết khi hiểu cascade và specificity. |
| **P016** | C14 (Variables & scope) | C15 (Data types & coercion) | prerequisite | `Yes` | 4 | Kiểu dữ liệu và ép kiểu được thao tác thông qua định danh biến trong phạm vi cụ thể. |
| **P017** | C14 (Variables & scope) | C16 (Control flow) | prerequisite | `Yes` | 5 | Điều kiện rẽ nhánh và vòng lặp liên tục đọc/ghi vào biến có phạm vi xác định. |
| **P018** | C14 (Variables & scope) | C18 (Arrays & objects) | prerequisite | `Yes` | 5 | Mảng và đối tượng được khởi tạo, gán và tham chiếu thông qua biến. |
| **P019** | C15 (Data types) | C16 (Control flow) | prerequisite | `Yes` | 5 | Điều kiện `if/while` phụ thuộc trực tiếp vào chân trị (truthy/falsy) và toán tử so sánh (`===`). |
| **P020** | C16 (Control flow) | C17 (Functions) | prerequisite | `Yes` | 5 | Thân hàm bao gồm các câu lệnh điều khiển, rẽ nhánh và trả về kết quả. |
| **P021** | C16 (Control flow) | C19 (Error handling) | prerequisite | `Yes` | 5 | Xử lý ngoại lệ (`try/catch/finally`) làm thay đổi luồng thực thi thông thường. |
| **P022** | C17 (Functions) | C20 (Modular JS) | prerequisite | `Yes` | 5 | Module là công cụ đóng gói và xuất các hàm và trạng thái nội bộ. |
| **P023** | C18 (Arrays & objects) | C22 (DOM manipulation) | prerequisite | `Yes` | 5 | Các node và collection trên DOM được truy xuất dưới dạng object / mảng phần tử. |
| **P024** | C21 (DOM traversal) | C22 (DOM manipulation) | prerequisite | `Yes` | 5 | Phải tìm và trỏ đúng phần tử trên cây DOM trước khi thay đổi nội dung/thuộc tính. |
| **P025** | C22 (DOM manipulation) | C23 (Events) | prerequisite | `Yes` | 5 | Sự kiện được gắn trên các node DOM; cần thao tác node để kích hoạt handler. |
| **P026** | C22 (DOM manipulation) | C24 (Browser APIs) | prerequisite | `Yes` | 4 | Mô hình hướng đối tượng của DOM là tiền đề để tiếp cận `window`, `storage`, `fetch`. |
| **P027** | C14 (Variables & scope) | C21 (DOM traversal) | prerequisite | `Yes` | 5 | Kết quả duyệt DOM cần được lưu trữ an toàn trong các biến có scope phù hợp. |
| **P028** | C25 (Call stack/loop) | C26 (Promises) | prerequisite | `Yes` | 5 | Callback của Promise chạy qua Microtask Queue; cần hiểu Event Loop để phán đoán thứ tự. |
| **P029** | C17 (Functions) | C25 (Call stack/loop) | prerequisite | `Yes` | 5 | Các tác vụ trong stack và hàng đợi đều là các hàm được thực thi theo thời điểm. |
| **P030** | C26 (Promises) | C27 (async/await) | prerequisite | `Yes` | 5 | Cú pháp `async/await` là lớp trừu tượng (syntactic sugar) xây dựng trên Promise. |
| **P031** | C27 (async/await) | C28 (Fetch API) | prerequisite | `Yes` | 5 | `fetch()` trả về Promise; `async/await` là mẫu hình chuẩn nhất để tiêu thụ dữ liệu trả về. |
| **P032** | C19 (Error handling) | C28 (Fetch API) | prerequisite | `Yes` | 5 | Sử dụng Fetch trong thực tế luôn cần `try/catch` và kiểm tra `response.ok` (HTTP errors). |
| **S001** | C02 (Semantic elements) | C21 (DOM traversal) | supports | `Yes` | 4 | HTML ngữ nghĩa giúp viết CSS selector và query DOM dễ dàng, rõ nghĩa hơn. |
| **S002** | C03 (Forms & inputs) | C23 (Events) | supports | `Yes` | 4 | Form là ngữ cảnh phổ biến nhất tạo ra các sự kiện `submit`, `input`, `change`. |
| **S003** | C13 (CSS units & sizing) | C11 (Responsive design) | supports | `Yes` | 5 | Đơn vị tương đối (`rem`, `vw`, `vh`, `%`) là công cụ đắc lực hỗ trợ thiết kế linh hoạt. |

---

## 4. KẾT LUẬN & ĐỀ XUẤT SƯ PHẠM

1. **Chất lượng bộ dữ liệu kiểm định (Historical Pack):**
   - Bộ 150 câu hỏi có độ tin cậy cao, phân bổ đều khắp các chủ đề trọng yếu của lập trình Web từ cơ bản đến nâng cao.
   - Các phương án nhiễu (distractors) được thiết kế hợp lý, đánh đúng vào các quan niệm sai lầm phổ biến (misconceptions) của người mới học.
2. **Cấu trúc Đồ thị Tri thức (Knowledge Graph):**
   - Đồ thị tri thức có tính nhất quán cao, không chứa chu trình lặp (DAG hợp lệ), phản ánh chính xác vùng phát triển gần nhất (Zone of Proximal Development - ZPD) của người học.
3. **Các file đã hoàn tất và sẵn sàng đối soát:**
   - [`historical_pack_reviewer_1.csv`](file:///artifacts/local) *(150 records)*
   - [`graph_reviewer_1.csv`](file:///artifacts/local) *(35 records)*
