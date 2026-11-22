# Independent Question Review Form

Candidate: `3.0.0-candidate.1`

Reviewer: ____________________  Date: ____________________

Complete independently. Do not view the other reviewer's decisions before submission.

## Q001

Thẻ nào phải nằm ngay sau `<!DOCTYPE html>` để bắt đầu tài liệu HTML hợp lệ?

- A: `<head>`
- B: `<body>`
- . `<html>`
- . `<meta>`

Keyed answer: `C`  Concept: HTML document structure  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q002

Phần tử nào chứa tiêu đề tab trình duyệt (`<title>`) và metadata?

- A: `<head>`
- B: `<body>`
- . `<header>`
- . `<main>`

Keyed answer: `A`  Concept: HTML document structure  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q003

Giả sử HTTP response không khai báo charset, khai báo nào trong `<head>` đặt encoding UTF-8 cho tài liệu HTML?

- A: `<body lang="vi">`
- B: `<meta charset="UTF-8">`
- . `<script encoding="UTF-8">`
- . `<style>html { encoding: UTF-8; }</style>`

Keyed answer: `B`  Concept: HTML document structure  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q004

Đoạn sau có vấn đề gì?
```html
<html>
  <body>
    <head><title>Trang</title></head>
    <p>Nội dung</p>
  </body>
</html>
```

- A: `<p>` phải nằm trong `<div>`
- B: Thiếu `<!DOCTYPE html>` nên không chạy được
- . `<title>` không được phép có tiếng Việt
- . `<head>` bị đặt nhầm trong `<body>`

Keyed answer: `D`  Concept: HTML document structure  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q005

Thuộc tính `lang` nên đặt ở đâu để hỗ trợ trình đọc màn hình và dịch tự động cho cả trang?

- A: Trên thẻ `<body>`
- B: Trên thẻ `<meta>` trong `<head>`
- . Trên thẻ `<html>`
- . Trên thẻ `<title>`

Keyed answer: `C`  Concept: HTML document structure  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q006

Thẻ nào phù hợp nhất cho phần thanh điều hướng chính của trang?

- A: `<div>`
- B: `<nav>`
- . `<section>`
- . `<aside>`

Keyed answer: `B`  Concept: Semantic elements  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q007

Nên dùng thẻ nào cho phần nội dung chính (duy nhất) của một trang?

- A: `<main>`
- B: `<article>`
- . `<section>`
- . `<div id="main">`

Keyed answer: `A`  Concept: Semantic elements  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q008

Đoạn sau dùng sai ngữ nghĩa ở đâu?
```html
<article>
  <nav>Tin nóng</nav>
  <h1>Tiêu đề</h1>
  <section>Nội dung bài</section>
</article>
```

- A: `<article>` không được chứa `<section>`
- B: `<h1>` không được đặt trong `<article>`
- . `<section>` bắt buộc phải có `id`
- . `<nav>` dùng cho dòng chữ 'Tin nóng' — không phải danh sách liên kết điều hướng

Keyed answer: `D`  Concept: Semantic elements  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q009

Nhà phát triển muốn đánh dấu một bài đăng blog có thể đứng độc lập (có thể chia sẻ riêng). Thẻ đúng là?

- A: `<section>`
- B: `<article>`
- . `<div>`
- . `<aside>`

Keyed answer: `B`  Concept: Semantic elements  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q010

Trong đoạn sau, thẻ nào nên được thay bằng `<figure>`+`<figcaption>`?
```html
<div class="photo">
  <img src="mountain.jpg" alt="Núi">
  <p class="caption">Ảnh chụp tháng 3</p>
</div>
```

- A: Chỉ cần thay `<div>` bằng `<section>`
- B: Xoá `<p>` vì ảnh đã có `alt`
- . Bọc `<img>` + caption bằng `<figure>`, đổi `<p class="caption">` thành `<figcaption>`
- . Bọc bằng `<article>` và giữ nguyên `<p>`

Keyed answer: `C`  Concept: Semantic elements  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q011

Loại input nào cung cấp ngữ nghĩa nhập số và thường gợi ý bàn phím số trên thiết bị di động?

- A: `<input type="number">`
- B: `<input type="text">`
- . `<input type="string">`
- . `<input type="int">`

Keyed answer: `A`  Concept: Forms & input types  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q012

Thuộc tính nào liên kết `<label>` với input tương ứng?

- A: `name`
- B: `ref`
- . `target`
- . `for` (trỏ tới `id` của input)

Keyed answer: `D`  Concept: Forms & input types  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q013

Vì sao form sau không gửi được dữ liệu lên server?
```html
<form action="/submit">
  <input type="text" placeholder="Email">
  <button>Gửi</button>
</form>
```

- A: Thiếu `method="post"`
- B: `<button>` phải có `type="submit"`
- . Input thiếu thuộc tính `name` nên không có key khi submit
- . `placeholder` chặn việc gửi dữ liệu

Keyed answer: `C`  Concept: Forms & input types  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q014

Cần input cho ngày sinh, cho phép người dùng chọn qua date picker native. Chọn đáp án đúng:

- A: `<input type="date">`
- B: `<input type="text" pattern="\d{4}-\d{2}-\d{2}">`
- . `<input type="datetime">`
- . `<input type="calendar">`

Keyed answer: `A`  Concept: Forms & input types  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q015

Đoạn sau có bug gì?
```html
<form>
  <input type="radio" name="plan" value="free"> Free
  <input type="radio" name="size" value="pro"> Pro
  <input type="radio" name="tier" value="biz"> Business
</form>
```

- A: Radio không thể chứa `value`
- B: Các radio có `name` khác nhau nên có thể chọn cả 3 — chúng không còn loại trừ lẫn nhau
- . Phải dùng `type="checkbox"` cho chọn 1 trong nhiều
- . Thiếu thuộc tính `checked` mặc định

Keyed answer: `B`  Concept: Forms & input types  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q016

Thuộc tính nào cung cấp văn bản thay thế cho ảnh?

- A: `title`
- B: `aria-label`
- . `caption`
- . `alt`

Keyed answer: `D`  Concept: Accessibility basics  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q017

Ảnh trang trí (không mang nội dung) nên có `alt` như thế nào?

- A: `alt="decoration"`
- B: Bỏ `alt` đi
- . `alt="image"`
- . `alt=""` (chuỗi rỗng)

Keyed answer: `D`  Concept: Accessibility basics  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q018

Nút icon chỉ có hình SVG, không có chữ. Cách thêm nhãn cho screen reader đúng nhất?

- A: Không cần — screen reader tự đoán
- B: Dùng `aria-label="Đóng"` trên `<button>`
- . Đặt `title="Đóng"` trên `<button>`
- . Đặt `alt="Đóng"` trên `<svg>`

Keyed answer: `B`  Concept: Accessibility basics  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q019

Đoạn code có issue a11y nào nghiêm trọng nhất?
```html
<div onclick="submitForm()">Gửi</div>
```

- A: Không có màu viền
- B: Thiếu `id`
- . Không focus được bằng bàn phím và screen reader không thông báo là 'button'
- . `<div>` không chứa được text

Keyed answer: `C`  Concept: Accessibility basics  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q020

Modal dialog bật lên nhưng focus vẫn ở nút phía sau, Tab nhảy ra khỏi modal. Fix đúng chuẩn là?

- A: Dùng `role="dialog"` + `aria-modal="true"`, move focus vào modal khi mở, trap focus trong modal, trả về trigger khi đóng
- B: Đặt `z-index: 9999` cho modal
- . Set `autofocus` cho input đầu tiên và CSS `pointer-events: none` cho nền
- . Dùng `<dialog>` và không cần gì thêm

Keyed answer: `A`  Concept: Accessibility basics  Intended difficulty: `hard`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q021

Thẻ `<title>` ảnh hưởng đến điều gì?

- A: Tên hiển thị trên tab và kết quả tìm kiếm
- B: Màu sắc của tab trình duyệt
- . Cỡ chữ mặc định của trang
- . Thứ tự render DOM

Keyed answer: `A`  Concept: Metadata & SEO basics  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q022

Thẻ meta nào thường được dùng để viết mô tả ngắn cho kết quả tìm kiếm?

- A: `<meta name="summary">`
- B: `<meta name="seo">`
- . `<meta name="description">`
- . `<meta http-equiv="description">`

Keyed answer: `C`  Concept: Metadata & SEO basics  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q023

Trang responsive hiển thị đúng trên mobile cần meta tag nào trong `<head>`?

- A: `<meta charset="utf-8">`
- B: `<meta name="viewport" content="width=device-width, initial-scale=1">`
- . `<meta name="mobile" content="true">`
- . `<meta name="responsive" content="1">`

Keyed answer: `B`  Concept: Metadata & SEO basics  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q024

Nhóm tag nào phù hợp cho preview đẹp khi share link lên Facebook/LinkedIn?

- A: Microdata JSON-LD
- B: `<meta name="share">`
- . `<link rel="preview">`
- . Open Graph (`og:title`, `og:image`, `og:description`)

Keyed answer: `D`  Concept: Metadata & SEO basics  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q025

Trang có 2 URL khác nhau (`/san-pham?id=5` và `/san-pham/iphone`) trỏ về cùng nội dung. Để tránh duplicate content cho SEO, cần dùng:

- A: Thêm `<link rel="canonical" href="...">` trỏ về URL chuẩn
- B: Thêm `<meta name="robots" content="noindex">`
- . Chặn bằng `robots.txt`
- . Dùng `<meta name="keywords">` trùng nhau

Keyed answer: `A`  Concept: Metadata & SEO basics  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q026

Thẻ HTML nào không cần thẻ đóng?

- A: `<div>`
- B: `<p>`
- . `<section>`
- . `<img>`

Keyed answer: `D`  Concept: HTML validation  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q027

Đoạn nào hợp lệ theo HTML5?

- A: `<p>Hello <div>World</div></p>`
- B: `<ul><li>Item</ul>`
- . `<section><h2>Tiêu đề</h2><p>Nội dung</p></section>`
- . `<a href="#"><button>Click</button></a>`

Keyed answer: `C`  Concept: HTML validation  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q028

Đoạn nào sai về mặt cấu trúc?
```html
<ul>
  <li>A</li>
  <p>Ghi chú</p>
  <li>B</li>
</ul>
```

- A: `<li>` không được chứa text thuần
- B: `<ul>` chỉ được chứa `<li>` trực tiếp — `<p>` ở đây là invalid
- . Cần dùng `<ol>` thay vì `<ul>`
- . Thứ tự `<li>` A, B là sai

Keyed answer: `B`  Concept: HTML validation  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q029

Thuộc tính boolean trong HTML (ví dụ `disabled`) nên viết như thế nào?

- A: `disabled="true"`
- B: Chỉ cần có mặt: `<input disabled>` (hoặc `disabled="disabled"`)
- . `disabled="yes"`
- . `disabled="1"`

Keyed answer: `B`  Concept: HTML validation  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q030

Tại sao đoạn sau tạo ra warning khi validate?
```html
<img src="logo.png">
```

- A: Thiếu `</img>`
- B: `src` không được chứa đuôi `.png`
- . Thiếu thuộc tính `alt` — bắt buộc cho accessibility
- . Thiếu `width` và `height`

Keyed answer: `C`  Concept: HTML validation  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q031

Thứ tự các lớp trong box model từ trong ra ngoài là?

- A: content → padding → border → margin
- B: margin → border → padding → content
- . padding → content → margin → border
- . border → margin → padding → content

Keyed answer: `A`  Concept: Box model  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q032

`box-sizing: border-box` thay đổi điều gì?

- A: Loại bỏ margin
- B: Cho phép content vượt ra ngoài
- . Chuyển element thành `inline`
- . `width` tính gồm cả padding và border

Keyed answer: `D`  Concept: Box model  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q033

Một `<div>` có `width: 200px; padding: 20px; border: 2px solid; box-sizing: content-box;`. Chiều rộng thực tế hiển thị là?

- A: 200px
- B: 244px
- . 220px
- . 240px

Keyed answer: `B`  Concept: Box model  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q034

Hai `<p>` liên tiếp có `margin-top: 20px` và `margin-bottom: 30px`. Khoảng cách thực tế giữa chúng là?

- A: 30px (margin collapse — lấy giá trị lớn hơn)
- B: 50px
- . 20px
- . 0px

Keyed answer: `A`  Concept: Box model  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q035

Muốn border dày thêm không làm xô lệch layout ngang, nên dùng:

- A: Đặt `box-sizing: border-box` và cho border 'ăn' vào bên trong `width`
- B: Dùng `outline` (không chiếm chỗ trong box)
- . Cả A và B đều đúng tuỳ trường hợp
- . Chỉ cần tăng `border-width`

Keyed answer: `C`  Concept: Box model  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q036

`display: none` và `visibility: hidden` khác nhau ở điểm nào?

- A: Không khác gì
- B: `none` chỉ ẩn trên mobile
- . `hidden` chặn click; `none` không
- . `none` xoá khỏi layout; `hidden` vẫn chiếm chỗ

Keyed answer: `D`  Concept: Display & positioning  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q037

Element có `position: absolute` sẽ được định vị theo tổ tiên gần nhất có thuộc tính nào?

- A: `display: block`
- B: `position` khác `static` (relative/absolute/fixed/sticky)
- . `float: left`
- . `overflow: hidden`

Keyed answer: `B`  Concept: Display & positioning  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q038

Header dính trên đầu khi scroll, nhưng tới section tiếp theo thì thôi. Cách CSS phù hợp nhất:

- A: `position: fixed; top: 0;`
- B: `position: absolute; top: 0;`
- . `position: sticky; top: 0;`
- . `position: relative; top: 0;`

Keyed answer: `C`  Concept: Display & positioning  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q039

Vì sao menu dropdown `.menu` không nằm đè lên nội dung mà lại bị đẩy xuống?
```css
.menu { position: absolute; top: 100%; }
.parent { /* (nothing) */ }
```

- A: `.parent` không có `position` (không phải containing block), nên `.menu` nhảy ra ngoài
- B: Thiếu `z-index`
- . Phải dùng `position: fixed`
- . `top: 100%` không hợp lệ

Keyed answer: `A`  Concept: Display & positioning  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q040

Stacking context của một element KHÔNG được tạo bởi điều nào sau đây?

- A: `position: relative` + `z-index: 1`
- B: `opacity: 0.99`
- . `transform: translate(0)`
- . `position: static` (mặc định, không có z-index)

Keyed answer: `D`  Concept: Display & positioning  Intended difficulty: `hard`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q041

Trục chính (main axis) mặc định của `display: flex` là?

- A: ngang (row)
- B: dọc (column)
- . phụ thuộc `direction`
- . không có trục chính

Keyed answer: `A`  Concept: Flexbox  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q042

Để căn 3 item giữa theo cả 2 chiều trong container flex, dùng:

- A: `text-align: center; vertical-align: middle;`
- B: `justify-content: center; align-items: center;`
- . `margin: auto` trên container
- . `align-content: center` duy nhất

Keyed answer: `B`  Concept: Flexbox  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q043

Sự khác nhau giữa `align-items` và `align-content` là?

- A: Không khác
- B: `align-items` dùng cho grid; `align-content` cho flex
- . `align-content` dùng cho text; `align-items` cho container
- . `align-items` căn item trong 1 hàng; `align-content` chỉ có hiệu lực khi có nhiều dòng (flex-wrap)

Keyed answer: `D`  Concept: Flexbox  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q044

Bug: 3 item trong flex, 1 item dài quá gây tràn. Bạn muốn chúng xuống dòng thay vì tràn. Thêm:

- A: `flex-grow: 0;` trên item
- B: `overflow: hidden;` trên container
- . `flex-wrap: wrap;` trên container
- . `white-space: nowrap;`

Keyed answer: `C`  Concept: Flexbox  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q045

`flex: 1 1 200px` có ý nghĩa gì?

- A: grow=1, shrink=1, basis=200px — co/giãn linh hoạt từ kích thước gốc 200px
- B: width=200px cố định
- . max-width=200px
- . padding=200px

Keyed answer: `A`  Concept: Flexbox  Intended difficulty: `hard`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q046

Bug: bạn muốn sidebar rộng 250px CỐ ĐỊNH và main chiếm hết còn lại. Cái nào đúng?
```css
.container { display: flex; }
.sidebar { /* ??? */ }
.main    { /* ??? */ }
```

- A: `.sidebar { width: 250px; }  .main { flex: 1; }`
- B: `.sidebar { flex: 0 0 250px; }  .main { flex: 1; }`
- . `.sidebar { flex: 1 1 250px; }  .main { flex: 1; }`
- . `.sidebar { width: 250px; flex: 1; }  .main { width: 100%; }`

Keyed answer: `B`  Concept: Flexbox  Intended difficulty: `hard`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q047

Để tạo grid 3 cột bằng nhau, bạn viết:

- A: `grid-template-columns: 1 1 1;`
- B: `grid-columns: 3;`
- . `grid-template-columns: repeat(3, 1fr);`
- . `columns: 3;`

Keyed answer: `C`  Concept: Grid layout  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q048

Khác biệt chính giữa `gap` của grid và `margin` giữa các item là?

- A: `gap` chỉ hoạt động ngang
- B: `margin` không dùng được trong grid
- . Chúng hoàn toàn tương đương
- . `gap` chỉ tạo khoảng giữa các ô, không áp dụng cho mép ngoài; `margin` luôn áp cả 4 phía

Keyed answer: `D`  Concept: Grid layout  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q049

Item muốn chiếm 2 cột và 1 hàng trong grid, dùng:

- A: `grid-column: span 2;`
- B: `grid-row: 2;`
- . `col-span: 2;`
- . `width: 200%;`

Keyed answer: `A`  Concept: Grid layout  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q050

Gallery responsive: số cột tự điều chỉnh, mỗi cột tối thiểu 200px, lấp đầy hàng. Pattern nào đúng?

- A: `grid-template-columns: repeat(4, 200px);`
- B: `grid-template-columns: 200px 200px 200px;`
- . `grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));`
- . `grid-template-columns: auto;`

Keyed answer: `C`  Concept: Grid layout  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q051

Layout 'holy grail' 3 cột (sidebar—main—sidebar, header+footer full) có thể viết ngắn gọn nhất với:

- A: `float` + `clear`
- B: `grid-template-areas` với các tên vùng ('header', 'sidebar', 'main', 'footer')
- . Nested flexbox
- . `position: absolute` cho từng vùng

Keyed answer: `B`  Concept: Grid layout  Intended difficulty: `hard`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q052

Thiết kế mobile-first yêu cầu áp dụng layout mới khi viewport rộng từ 768 CSS pixel. Media query nào đúng?

- A: `@media tablet { ... }`
- B: `@device(min-width: 768px) { ... }`
- . `@responsive (768px) { ... }`
- . `@media (min-width: 768px) { ... }`

Keyed answer: `D`  Concept: Responsive design  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q053

Mobile-first nghĩa là?

- A: Chỉ hỗ trợ điện thoại
- B: Dùng Bootstrap
- . Viết style base cho mobile, rồi dùng `min-width` media query mở rộng cho màn lớn hơn
- . Luôn đặt `max-width: 600px`

Keyed answer: `C`  Concept: Responsive design  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q054

`max-width: 100%` trên `<img>` giải quyết vấn đề gì?

- A: Tự crop ảnh
- B: Ngăn ảnh vượt quá container cha khi viewport nhỏ
- . Thay đổi format ảnh
- . Lazy-load ảnh

Keyed answer: `B`  Concept: Responsive design  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q055

Đơn vị nào phù hợp nhất cho font-size có thể scale theo kích thước chữ gốc người dùng?

- A: `rem` hoặc `em`
- B: `px`
- . `pt`
- . `cm`

Keyed answer: `A`  Concept: Responsive design  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q056

Bug: trên iPhone notch, content bị cắt ở viền trái/phải dù đã set `max-width: 100%`. Fix tốt nhất?

- A: Tăng `z-index`
- B: Đổi `max-width` sang `100vw`
- . Gỡ bỏ meta viewport
- . Thêm `padding: env(safe-area-inset-left) env(safe-area-inset-right)` và `<meta name="viewport" content="viewport-fit=cover">`

Keyed answer: `D`  Concept: Responsive design  Intended difficulty: `hard`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q057

Selector nào có độ đặc hiệu (specificity) cao nhất?

- A: `div p.active`
- B: `.title`
- . `p`
- . `#main .title`

Keyed answer: `D`  Concept: Specificity & cascade  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q058

Nếu 2 rule có cùng specificity, rule nào thắng?

- A: Rule viết sau trong source
- B: Rule viết trước
- . Luôn lấy `!important`
- . Ngẫu nhiên

Keyed answer: `A`  Concept: Specificity & cascade  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q059

Đoạn CSS sau, `.btn` màu gì?
```css
.btn { color: red; }
#app .btn { color: blue; }
.btn.primary { color: green; }
```
```html
<button class="btn primary">X</button>
```
(button nằm trong `#app`)

- A: red
- B: green
- . blue
- . màu mặc định

Keyed answer: `C`  Concept: Specificity & cascade  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q060

Một rule legacy dùng `.legacy-red { color: red !important; }`. Cách sửa bền vững nhất để component hiển thị màu xanh là gì?

- A: Chỉ thêm inline `style="color: blue"` không có `!important`
- B: Refactor bỏ `!important` không cần thiết và định nghĩa lại cascade có chủ đích
- . Thêm một rule `color: blue` có specificity thấp hơn
- . Xóa phần tử khỏi DOM

Keyed answer: `B`  Concept: Specificity & cascade  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q061

Element có cả inline style `style="color: red"` và rule `.x { color: blue !important }`. Màu hiển thị là?

- A: red
- B: blue
- . màu mặc định
- . không xác định

Keyed answer: `B`  Concept: Specificity & cascade  Intended difficulty: `hard`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q062

Đơn vị nào là tương đối theo font-size của ROOT element?

- A: `em`
- B: `px`
- . `rem`
- . `vh`

Keyed answer: `C`  Concept: CSS units & sizing  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q063

`100vh` nghĩa là?

- A: 100 pixel theo chiều dọc
- B: 100% chiều cao container cha
- . 100 phần trăm font-size
- . 100% của chiều cao viewport

Keyed answer: `D`  Concept: CSS units & sizing  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q064

Hai thẻ có `font-size: 2em` lồng nhau, root font-size 16px. Font-size thẻ con là?

- A: 64px
- B: 16px
- . 32px
- . 128px

Keyed answer: `A`  Concept: CSS units & sizing  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q065

Thiết kế yêu cầu border luôn dày đúng 1 CSS pixel và không scale theo font. Đơn vị nào diễn đạt trực tiếp nhất?

- A: `em`
- B: `px`
- . `%`
- . `vh`

Keyed answer: `B`  Concept: CSS units & sizing  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q066

Bug: set `height: 100%` cho `<div>` con nhưng không cao gì cả. Vì sao?

- A: `height` không chấp nhận `%`
- B: Phải dùng `min-height`
- . Cần `display: flex` trên cha
- . `height: 100%` chỉ hoạt động khi element cha có height xác định

Keyed answer: `D`  Concept: CSS units & sizing  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q067

`let` khác `var` ở điểm quan trọng nhất là?

- A: `let` có block scope, `var` có function scope
- B: `let` chạy nhanh hơn
- . `var` là chuẩn mới hơn
- . `let` không thể gán lại

Keyed answer: `A`  Concept: Variables & scope  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q068

Output của đoạn sau?
```js
console.log(x);
var x = 10;
```

- A: 10
- B: ReferenceError
- . undefined
- . null

Keyed answer: `C`  Concept: Variables & scope  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q069

Đoạn sau in ra gì 3 lần?
```js
for (var i = 0; i < 3; i++) {
  setTimeout(() => console.log(i), 0);
}
```

- A: 3, 3, 3
- B: 0, 1, 2
- . undefined, undefined, undefined
- . lỗi runtime

Keyed answer: `A`  Concept: Variables & scope  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q070

`const user = { name: 'A' }; user.name = 'B';` — dòng thứ 2 có hợp lệ không?

- A: Không, `const` cấm sửa đổi object
- B: Có — `const` chặn gán lại biến, không freeze object; dùng `Object.freeze` để bất biến
- . Không, runtime error
- . Chỉ hợp lệ trong strict mode

Keyed answer: `B`  Concept: Variables & scope  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q071

Đoạn sau in ra gì?
```js
let a = 1;
{
  let a = 2;
  console.log(a);
}
console.log(a);
```

- A: 1 rồi 1
- B: 2 rồi 2
- . SyntaxError
- . 2 rồi 1

Keyed answer: `D`  Concept: Variables & scope  Intended difficulty: `hard`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q072

`typeof null` trong JavaScript trả về?

- A: `"null"`
- B: `"undefined"`
- . `"object"` (lịch sử để lại)
- . `"nil"`

Keyed answer: `C`  Concept: Data types & coercion  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q073

`'5' + 3` và `'5' - 3` trả về gì?

- A: `8` và `2`
- B: `'53'` và `'2'`
- . Cả hai lỗi runtime
- . `'53'` và `2`

Keyed answer: `D`  Concept: Data types & coercion  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q074

Vì sao `0.1 + 0.2 === 0.3` trả về `false`?

- A: Floating point IEEE-754 không biểu diễn chính xác được 0.1 và 0.2
- B: Do lỗi V8
- . `===` không hoạt động với số
- . Vì 0.3 là số nguyên

Keyed answer: `A`  Concept: Data types & coercion  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q075

Khi nào nên dùng `==` thay vì `===`?

- A: Luôn dùng `==`
- B: Gần như không bao giờ; chỉ dùng khi muốn gộp check `null` và `undefined` cùng lúc (`x == null`)
- . Khi so sánh số
- . Khi so sánh string

Keyed answer: `B`  Concept: Data types & coercion  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q076

Trong đoạn code sau, output là gì?
```js
const first = [] + {};
const second = {} + [];
console.log(first, second);
```

- A: `"[object Object]"` và `0`
- B: `0` và `0`
- . `"[object Object]"` và `"[object Object]"`
- . Cả hai đều `NaN`

Keyed answer: `C`  Concept: Data types & coercion  Intended difficulty: `hard`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q077

Vòng lặp nào đảm bảo chạy ÍT NHẤT một lần?

- A: `while`
- B: `for`
- . `for...of`
- . `do...while`

Keyed answer: `D`  Concept: Control flow  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q078

`break` trong `switch` dùng để?

- A: Kết thúc toàn chương trình
- B: Ngăn fall-through sang `case` tiếp theo
- . Gọi hàm
- . Ném exception

Keyed answer: `B`  Concept: Control flow  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q079

Giá trị nào là FALSY trong JS?

- A: `0`, `""`, `null`, `undefined`, `NaN`, `false`
- B: `"false"` (chuỗi)
- . `"0"` (chuỗi)
- . `[]` (mảng rỗng)

Keyed answer: `A`  Concept: Control flow  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q080

Đoạn code nào tương đương `if (user && user.name) return user.name;` nhưng ngắn gọn ES2020?

- A: `return user.name || null;`
- B: `return user.name ?? null;`
- . `return user?.name;`
- . `return !!user.name;`

Keyed answer: `C`  Concept: Control flow  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q081

Đoạn nào in `"A"`?
```js
const x = 0;
if (x) console.log('A');
else console.log('B');
```

- A: A
- B: Cả A và B
- . B
- . Không in gì

Keyed answer: `C`  Concept: Control flow  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q082

Arrow function `() => ({ x: 1 })` khác gì `() => { x: 1 }`?

- A: Không khác
- B: Bản đầu trả về object, bản sau là block có label `x:` và trả về `undefined`
- . Cả hai đều lỗi syntax
- . Bản sau trả về mảng

Keyed answer: `B`  Concept: Functions & closures  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q083

Closure là gì?

- A: Một phương thức của Object
- B: Cú pháp `function()`
- . Loop không bao giờ kết thúc
- . Hàm ghi nhớ được các biến từ scope ngoài lúc được định nghĩa

Keyed answer: `D`  Concept: Functions & closures  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q084

Output?
```js
function counter() {
  let c = 0;
  return () => ++c;
}
const inc = counter();
console.log(inc(), inc(), inc());
```

- A: 1 2 3
- B: 0 0 0
- . 1 1 1
- . undefined

Keyed answer: `A`  Concept: Functions & closures  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q085

`this` trong arrow function được bind như thế nào?

- A: Bind theo lexical scope ngoài — không thay đổi khi gọi
- B: Luôn là `window`
- . Giống `this` của function thường
- . `undefined` trong strict mode

Keyed answer: `A`  Concept: Functions & closures  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q086

Bug: code dưới không tăng đúng. Sửa thế nào?
```js
function make() {
  let list = [];
  for (var i = 0; i < 3; i++) {
    list.push(function () { return i; });
  }
  return list;
}
make().map(fn => fn()); // [3,3,3]
```

- A: Dùng `const`
- B: Đổi `function` thành arrow
- . Đổi `var i` thành `let i` (mỗi iteration có binding riêng cho closure)
- . Xoá `var`

Keyed answer: `C`  Concept: Functions & closures  Intended difficulty: `hard`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q087

Pattern nào KHÔNG phải ứng dụng thực tế của closure?

- A: Private state trong module
- B: Memoization cache riêng của 1 hàm
- . Gom event handler để giữ context
- . Tối ưu performance bằng cách tắt garbage collection

Keyed answer: `D`  Concept: Functions & closures  Intended difficulty: `hard`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q088

Phương thức nào trả về mảng MỚI đã biến đổi từng phần tử?

- A: `forEach`
- B: `map`
- . `push`
- . `sort`

Keyed answer: `B`  Concept: Arrays & objects  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q089

Cách tạo 1 bản shallow copy của object `o` là?

- A: `Object.copy(o)`
- B: `o.clone()`
- . `{...o}` hoặc `Object.assign({}, o)`
- . `new Object(o)`

Keyed answer: `C`  Concept: Arrays & objects  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q090

`arr.filter(x => x > 0).length` cho `[1, -2, 3, -4, 5]` là?

- A: 2
- B: 3
- . 5
- . 0

Keyed answer: `B`  Concept: Arrays & objects  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q091

Bug: tại sao `const clone = { ...original };` không copy được `nested.inner`?
```js
const original = { nested: { inner: 1 } };
const clone = { ...original };
clone.nested.inner = 99;
original.nested.inner // 99 ?!
```

- A: Spread là shallow copy — `nested` là reference chia sẻ
- B: `const` không cho clone
- . Spread không hợp lệ với object lồng
- . Chỉ lỗi ở Node.js

Keyed answer: `A`  Concept: Arrays & objects  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q092

Pattern nào chuyển `[{id:1}, {id:2}, {id:3}]` thành `{1:{id:1}, 2:{id:2}, 3:{id:3}}`?

- A: `arr.map(x => x)`
- B: `Object.assign(arr)`
- . `arr.filter(x => x.id)`
- . `arr.reduce((acc, x) => ({ ...acc, [x.id]: x }), {})`

Keyed answer: `D`  Concept: Arrays & objects  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q093

Cú pháp bắt lỗi trong JS là?

- A: `try { ... } except(e) { ... }`
- B: `on error do { ... }`
- . `rescue ... end`
- . `try { ... } catch (e) { ... }`

Keyed answer: `D`  Concept: Error handling  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q094

Khối `finally` chạy khi nào?

- A: Luôn chạy, bất kể có lỗi hay không, thậm chí có `return`
- B: Chỉ khi có lỗi
- . Chỉ khi không có lỗi
- . Khi `catch` rỗng

Keyed answer: `A`  Concept: Error handling  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q095

Cách ném lỗi tuỳ biến có thông tin rõ ràng?

- A: `throw "Something bad"`
- B: `return { error: true }`
- . `throw new Error("Something bad")` (có message + stack trace)
- . `console.error("bad")`

Keyed answer: `C`  Concept: Error handling  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q096

Bug: vì sao `try/catch` dưới không bắt được lỗi?
```js
try {
  setTimeout(() => { throw new Error('fail'); }, 0);
} catch (e) {
  console.log('caught', e);
}
```

- A: `throw` không hoạt động trong setTimeout
- B: Callback chạy async sau khi `try` đã kết thúc — `try/catch` đồng bộ không bắt được
- . Phải đặt `try` trong `setTimeout`
- . Cú pháp sai

Keyed answer: `B`  Concept: Error handling  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q097

Best practice khi bắt lỗi là?

- A: `catch (e) {}` — nuốt lỗi để UI đẹp
- B: Catch tất cả rồi tiếp tục như không có gì
- . Ném lại lỗi trong `finally`
- . Chỉ catch lỗi bạn biết cách xử lý; log hoặc re-throw lỗi ngoài dự tính

Keyed answer: `D`  Concept: Error handling  Intended difficulty: `hard`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q098

Cú pháp ES Modules export hàm `foo` là?

- A: `export function foo() {}`
- B: `module.exports = foo;`
- . `exports foo;`
- . `public foo`

Keyed answer: `A`  Concept: Modular JavaScript  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q099

Khác biệt quan trọng giữa named export và default export?

- A: Named export nhanh hơn
- B: Default export không được dùng trong TypeScript
- . Default export chỉ được có 1 / file; named có thể nhiều và bắt buộc dùng đúng tên lúc import
- . Default export luôn async

Keyed answer: `C`  Concept: Modular JavaScript  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q100

`import { foo } from './x.js'` sẽ nạp file thế nào?

- A: Mỗi lần import là chạy lại file
- B: Mỗi file được evaluate MỘT lần, kết quả cache lại — các import sau lấy từ cache
- . Import đồng bộ ngay cả với hàm async
- . Import không hỗ trợ relative path

Keyed answer: `B`  Concept: Modular JavaScript  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q101

Dynamic import dùng khi nào?

- A: Khi muốn tắt caching
- B: Khi muốn code-split, chỉ load module khi cần
- . Khi file quá nhỏ
- . Khi không có named export

Keyed answer: `B`  Concept: Modular JavaScript  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q102

`/a.js` được trả với cache lifetime dài. Source đã đổi `x` từ 1 thành 2 nhưng URL import không đổi và browser reuse cached response. Vì sao app vẫn thấy `x = 1`?

- A: Browser đang dùng response module đã cache; cần deploy đúng artifact và cache-bust/version URL
- B: `const` ngăn source code thay đổi giữa các lần deploy
- . Named export bắt buộc phải dùng `let`
- . ES modules không hỗ trợ số 2

Keyed answer: `A`  Concept: Modular JavaScript  Intended difficulty: `hard`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q103

Để lấy phần tử đầu tiên có class `.item` trong tài liệu, dùng?

- A: `document.getElement('.item')`
- B: `document.find('.item')`
- . `document.querySelector('.item')`
- . `document.select('.item')`

Keyed answer: `C`  Concept: DOM tree & traversal  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q104

Sự khác biệt giữa `children` và `childNodes` của một element là?

- A: Giống hệt nhau
- B: `children` deeper; `childNodes` chỉ 1 cấp
- . `children` là array; `childNodes` là object
- . `children` chỉ element con; `childNodes` bao gồm cả text node, comment

Keyed answer: `D`  Concept: DOM tree & traversal  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q105

Để lấy tổ tiên gần nhất match selector, dùng?

- A: `el.parentElement`
- B: `el.parentNode.className.find(...)`
- . `document.querySelector('.container')`
- . `el.closest('.container')`

Keyed answer: `D`  Concept: DOM tree & traversal  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q106

Bug: `document.getElementsByClassName('x')` trả về NodeList/HTMLCollection 'live'. Ý nghĩa của 'live' là?

- A: Chỉ làm việc khi tab còn mở
- B: Hiệu năng cao hơn `querySelectorAll`
- . Thay đổi theo DOM thật — thêm/xoá phần tử sẽ phản ánh ngay trong tham chiếu đã lấy
- . Là streaming từ server

Keyed answer: `C`  Concept: DOM tree & traversal  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q107

Đoạn sau có thể gây infinite loop. Vì sao?
```js
const items = document.getElementsByClassName('item');
for (let i = 0; i < items.length; i++) {
  const c = document.createElement('div');
  c.className = 'item';
  document.body.appendChild(c);
}
```

- A: HTMLCollection là LIVE — mỗi lần append, `items.length` tăng, vòng lặp không dừng
- B: `createElement` chặn vòng lặp
- . `i++` không chạy đúng
- . `className` không được đặt

Keyed answer: `A`  Concept: DOM tree & traversal  Intended difficulty: `hard`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q108

Cách an toàn đặt TEXT cho element (không chạy HTML) là?

- A: `el.innerHTML = text`
- B: `el.textContent = text`
- . `el.outerHTML = text`
- . `el.value = text`

Keyed answer: `B`  Concept: DOM manipulation  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q109

Để tạo phần tử mới rồi chèn vào cuối `<ul>`, đúng chuẩn?

- A: `ul.append('<li>new</li>')`
- B: `const li = document.createElement('li'); li.textContent='new'; ul.appendChild(li);`
- . `ul += '<li>new</li>'`
- . `ul.innerHTML = '<li>new</li>'` (sẽ xoá con cũ)

Keyed answer: `B`  Concept: DOM manipulation  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q110

Thêm/xoá class trên element, pattern hiện đại là?

- A: `el.className += ' x';` rồi split/replace thủ công
- B: `el.setAttribute('class', ...)`
- . `el.classList.add('x'); el.classList.remove('y'); el.classList.toggle('z');`
- . `el.style.class = 'x'`

Keyed answer: `C`  Concept: DOM manipulation  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q111

Bug: chèn 1000 `<li>` bằng append lần lượt rất chậm. Cách nào nhanh hơn?

- A: Dùng `DocumentFragment` để gom rồi append một lần
- B: `innerHTML += '<li>...'` trong vòng lặp
- . Dùng `setTimeout` giữa các append
- . Chuyển sang `<div>`

Keyed answer: `A`  Concept: DOM manipulation  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q112

Nguy cơ XSS trong đoạn sau là?
```js
el.innerHTML = `Hello, ${userInput}!`;
```

- A: Template literal không an toàn
- B: `${}` chặn Unicode
- . Không có nguy cơ
- . Nếu `userInput` chứa `<script>` hoặc event handler, nó có thể chạy trong trang

Keyed answer: `D`  Concept: DOM manipulation  Intended difficulty: `hard`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q113

Đăng ký listener click trên button, chuẩn hiện đại là?

- A: `btn.onclick = fn` (ghi đè handler cũ)
- B: `btn.on('click', fn)`
- . `on btn click fn`
- . `btn.addEventListener('click', fn)`

Keyed answer: `D`  Concept: Events & propagation  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q114

3 pha của event là?

- A: capturing → target → bubbling
- B: click → hover → focus
- . before → during → after
- . mount → update → unmount

Keyed answer: `A`  Concept: Events & propagation  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q115

`e.stopPropagation()` khác `e.preventDefault()` ở điểm nào?

- A: Giống hệt nhau
- B: `stopPropagation` ngăn hành vi mặc định
- . `stopPropagation` ngăn bubble; `preventDefault` ngăn hành vi mặc định (submit, follow link…)
- . Chỉ dùng được trong form

Keyed answer: `C`  Concept: Events & propagation  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q116

Event delegation là gì?

- A: Giao task cho web worker
- B: Đặt 1 listener trên element cha để xử lý cho nhiều con (dùng `e.target` để biết ai trigger)
- . Dispatch event lên server
- . Đặt event trong CSS

Keyed answer: `B`  Concept: Events & propagation  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q117

Bug: listener click trên `<a href="/go">` mở link dù đã gọi `e.stopPropagation()`. Vì sao và fix?

- A: `stopPropagation` sai cú pháp
- B: Phải throw error trong handler
- . Cần `e.preventDefault()` để ngăn navigation — `stopPropagation` không chặn default behavior
- . Dùng `return false` là đủ (luôn đúng)

Keyed answer: `C`  Concept: Events & propagation  Intended difficulty: `hard`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q118

`localStorage` và `sessionStorage` khác nhau chủ yếu ở?

- A: Dung lượng
- B: Encoding
- . Không khác
- . `localStorage` lưu qua các lần đóng tab; `sessionStorage` chỉ tồn tại trong phiên tab

Keyed answer: `D`  Concept: Browser APIs basics  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q119

Mô tả nào đúng nhất về `localStorage`?

- A: Dung lượng không giới hạn và thao tác bất đồng bộ
- B: API đồng bộ, lưu key/value dạng string, quota theo origin phụ thuộc trình duyệt
- . Luôn bị giới hạn chính xác 1 KB
- . Mỗi tab có vùng lưu trữ hoàn toàn tách biệt

Keyed answer: `B`  Concept: Browser APIs basics  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q120

Để đọc file người dùng upload phía client, dùng?

- A: `FileReader` API (readAsText, readAsDataURL…)
- B: `fs.readFile`
- . `localStorage.getItem`
- . `fetch('/file')`

Keyed answer: `A`  Concept: Browser APIs basics  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q121

`navigator.geolocation.getCurrentPosition` cần điều gì trên production web?

- A: Không cần gì
- B: Trang phải chạy HTTPS và người dùng phải cấp permission
- . Chỉ cần `localStorage` bật
- . Plugin bên ngoài

Keyed answer: `B`  Concept: Browser APIs basics  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q122

Bug: bạn cập nhật localStorage ở tab A, muốn tab B cùng origin nhận biết ngay. Cách đúng?

- A: Lắng nghe `storage` event trên `window` của tab B — nó firing khi tab KHÁC đổi localStorage
- B: Polling `setInterval` mỗi 100ms
- . Mở websocket riêng
- . Dùng `postMessage` giữa tab

Keyed answer: `A`  Concept: Browser APIs basics  Intended difficulty: `hard`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q123

JavaScript chạy đơn luồng nhưng 'bất đồng bộ' nhờ?

- A: Multi-threading native
- B: `async` keyword tự tạo thread mới
- . Call stack + task queue + event loop (xử lý callback khi stack rỗng)
- . Process fork

Keyed answer: `C`  Concept: Call stack & event loop  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q124

Thứ tự output?
```js
console.log('A');
setTimeout(() => console.log('B'), 0);
Promise.resolve().then(() => console.log('C'));
console.log('D');
```

- A: A B C D
- B: A D B C
- . A B D C
- . A D C B

Keyed answer: `D`  Concept: Call stack & event loop  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q125

Microtask và macrotask khác nhau ở điểm nào quan trọng?

- A: Microtask là thread riêng
- B: Microtask (Promise.then, queueMicrotask) được xử lý HẾT giữa 2 macrotask — ưu tiên cao hơn setTimeout
- . Macrotask luôn async hơn microtask
- . Không khác biệt trong browser

Keyed answer: `B`  Concept: Call stack & event loop  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q126

Không dùng Web Worker, cách nào giúp vòng lặp lớn trên main thread bớt khóa UI?

- A: Chỉ thêm từ khóa `async` nhưng không có điểm yield
- B: Đổi mọi biến `let` thành `const`
- . Chia thành chunk nhỏ và schedule chunk kế tiếp để trả quyền điều khiển cho event loop
- . Đưa toàn bộ vòng lặp vào một microtask duy nhất

Keyed answer: `C`  Concept: Call stack & event loop  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q127

`requestAnimationFrame(fn)` khác `setTimeout(fn, 16)` ở?

- A: Nhanh hơn 1000 lần
- B: Chạy trên thread khác
- . Không dùng được cho animation
- . rAF đồng bộ với refresh của màn hình; tạm dừng khi tab không nhìn thấy; tiết kiệm pin; hiệu ứng mượt

Keyed answer: `D`  Concept: Call stack & event loop  Intended difficulty: `hard`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q128

Output đoạn sau theo thứ tự?
```js
async function f() {
  console.log('1');
  await null;
  console.log('2');
}
console.log('3');
f();
console.log('4');
```

- A: 3 1 4 2
- B: 3 1 2 4
- . 1 3 4 2
- . 3 4 1 2

Keyed answer: `A`  Concept: Call stack & event loop  Intended difficulty: `hard`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q129

Tại sao callback `setTimeout(fn, 1)` đôi khi chạy sau 50ms thay vì 1ms?

- A: Timer là min-delay, không phải exact. Nếu main thread bận (sync code, microtask), callback phải chờ
- B: Chrome luôn làm tròn lên 50ms
- . `setTimeout` không hoạt động với delay < 4ms
- . OS không cho phép

Keyed answer: `A`  Concept: Call stack & event loop  Intended difficulty: `hard`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q130

3 trạng thái của Promise là?

- A: running → stopped → killed
- B: sync → async → done
- . wait → go → finish
- . pending → fulfilled → rejected (bất kỳ 1 trong 2 trạng thái cuối, không quay lại)

Keyed answer: `D`  Concept: Promises  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q131

`Promise.all([p1, p2])` khi `p2` reject sẽ?

- A: Tiếp tục chờ tất cả
- B: Tiếp tục như không có gì
- . Cả Promise.all reject với lý do của `p2`, kết quả các promise khác bị bỏ
- . Trả về `undefined`

Keyed answer: `C`  Concept: Promises  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q132

Bug: Promise sau in gì?
```js
Promise.resolve(1)
  .then(x => x + 1)
  .then(x => { throw new Error('oops'); })
  .then(x => console.log('A', x))
  .catch(e => console.log('B', e.message));
```

- A: A 2
- B: B oops
- . A 2 rồi B oops
- . Không in gì

Keyed answer: `B`  Concept: Promises  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q133

`Promise.race([p1, p2])` trả về gì?

- A: Promise chờ cả hai
- B: Promise settle theo promise nào settle TRƯỚC (fulfill hoặc reject)
- . Mảng kết quả
- . `undefined`

Keyed answer: `B`  Concept: Promises  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q134

Bug: 'unhandled promise rejection' xuất hiện trong console. Nguyên nhân phổ biến nhất?

- A: Thiếu semicolon
- B: Nhiều `.then()` quá
- . Promise reject mà không có `.catch()` hoặc try/catch (với await)
- . Dùng async trong class

Keyed answer: `C`  Concept: Promises  Intended difficulty: `hard`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q135

`Promise.allSettled` vs `Promise.all` — khi nào dùng allSettled?

- A: Khi bạn muốn biết kết quả của TẤT CẢ (kể cả failed) — ví dụ batch upload, báo cáo từng file
- B: Luôn thay thế Promise.all
- . Chỉ khi có đúng 2 promise
- . Chỉ với Promise đã fulfill

Keyed answer: `A`  Concept: Promises  Intended difficulty: `hard`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q136

Trong code sau, nếu `JSON.parse(raw)` ném lỗi đồng bộ thì Promise được trả về sẽ ở trạng thái nào?
```js
function getData() {
  return new Promise((resolve) => {
    const value = JSON.parse(raw);
    resolve(value);
  });
}
```

- A: Lỗi thoát đồng bộ khỏi `getData()` và Promise vẫn pending
- B: Promise resolve với `undefined`
- . JavaScript bỏ qua lỗi trong executor
- . Promise tự động bị reject với lỗi đó vì throw đồng bộ trong executor được Promise constructor bắt

Keyed answer: `D`  Concept: Promises  Intended difficulty: `hard`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q137

Từ khoá `await` chỉ hợp lệ trong?

- A: Trong bất kỳ hàm nào
- B: Hàm `async` (hoặc top-level trong ESM)
- . Trong class constructor
- . Trong loop thường

Keyed answer: `B`  Concept: async/await  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q138

Chạy song song 2 request với async/await, pattern đúng?

- A: `const a = await fetchA(); const b = await fetchB();` (chạy TUẦN TỰ!)
- B: Đặt 2 `await` trên 1 dòng
- . `const [a, b] = await Promise.all([fetchA(), fetchB()]);`
- . Dùng `yield`

Keyed answer: `C`  Concept: async/await  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q139

Async function luôn trả về?

- A: `undefined`
- B: Giá trị cuối cùng trong function
- . Iterator
- . Promise (giá trị return thành resolved; throw thành rejected)

Keyed answer: `D`  Concept: async/await  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q140

Bug: lặp qua mảng và gọi API tuần tự bằng `forEach` KHÔNG chờ. Lý do?

- A: `forEach` không hiểu Promise trả về từ callback — không await được
- B: `forEach` không chạy trong async
- . `await` không dùng được trong array
- . Lỗi V8

Keyed answer: `A`  Concept: async/await  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q141

Cần fetch 100 URL nhưng không muốn open 100 request cùng lúc. Pattern 'concurrency limit' đúng nhất?

- A: `Promise.all` với tất cả 100
- B: Tự viết pool size N (hoặc dùng library như `p-limit`) — giữ N request active, queue phần còn lại
- . Dùng `forEach` async
- . Dùng `setTimeout` thêm 10ms giữa các request

Keyed answer: `B`  Concept: async/await  Intended difficulty: `hard`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q142

Bug: bên trong async function, lỗi trong callback `setTimeout` KHÔNG bị bắt bởi `try/catch` ngoài. Giải pháp?

- A: Bọc setTimeout trong Promise rồi await nó; throw bên trong sẽ reject Promise và try/catch bắt được
- B: Ném lại bằng `throw` thủ công
- . Dùng `Promise.race`
- . Không thể fix

Keyed answer: `A`  Concept: async/await  Intended difficulty: `hard`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q143

Trường hợp nào một Promise chain ngắn có thể rõ ràng tương đương hoặc hơn `async/await`?

- A: Khi muốn chặn toàn bộ JavaScript thread
- B: Chỉ khi chạy Node.js
- . Không bao giờ; `.then` luôn sai
- . Một phép biến đổi ngắn như `fetch(url).then(r => r.json())` không cần nhiều bước tuần tự

Keyed answer: `D`  Concept: async/await  Intended difficulty: `hard`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q144

Lời gọi `fetch('/api/users')` trả về?

- A: JSON
- B: String
- . Promise<Response>
- . Array

Keyed answer: `C`  Concept: Fetch API  Intended difficulty: `easy`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q145

Bug: `fetch` với status 500 KHÔNG throw. Tại sao?

- A: Lỗi V8
- B: `fetch` cần `await` để throw
- . 500 là success trong HTTP
- . `fetch` chỉ reject khi lỗi mạng — status HTTP bất kỳ vẫn resolve; phải kiểm `res.ok` hoặc `res.status`

Keyed answer: `D`  Concept: Fetch API  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q146

Cách gửi body JSON đúng chuẩn là?

- A: `fetch(url, { body: obj })` (object raw)
- B: `fetch(url, { data: obj })`
- . `fetch(url, { method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(obj) })`
- . `fetch(url, JSON.stringify(obj))`

Keyed answer: `C`  Concept: Fetch API  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q147

Để gửi cookie cùng request cross-origin, cần?

- A: Chỉ cần thêm `credentials: 'include'`
- B: `credentials: 'include'` phía client + server set `Access-Control-Allow-Credentials: true` và origin cụ thể (không `*`)
- . Thay bằng XHR
- . Chẳng cần làm gì — cookie luôn gửi

Keyed answer: `B`  Concept: Fetch API  Intended difficulty: `medium`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q148

Lỗi CORS 'blocked by CORS policy: No Access-Control-Allow-Origin' xuất hiện khi?

- A: Response từ server khác origin KHÔNG có header `Access-Control-Allow-Origin` phù hợp — browser chặn ở client
- B: Client gửi sai URL
- . Server down
- . JS không parse được JSON

Keyed answer: `A`  Concept: Fetch API  Intended difficulty: `hard`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q149

Để huỷ một request `fetch` đang chạy, dùng?

- A: `fetch.cancel()`
- B: `AbortController` + signal: `fetch(url, { signal: controller.signal })`, `controller.abort()`
- . `clearTimeout`
- . Không thể huỷ

Keyed answer: `B`  Concept: Fetch API  Intended difficulty: `hard`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Q150

Khi thiết kế exponential backoff cho Fetch, hành vi nào nên tránh?

- A: Tự động retry lỗi client không tạm thời như 400/401/403/404 khi request không thay đổi
- B: Thêm jitter để giảm đồng bộ retry
- . Giới hạn số lần thử
- . Tôn trọng `Retry-After` khi server cung cấp

Keyed answer: `A`  Concept: Fetch API  Intended difficulty: `hard`

- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect
- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity
- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect
- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge
- Comment: __________________________________________________________

## Agreement Plan

After both forms are complete, calculate agreement for correctness, mapping,
and difficulty; count disputes and adjudications; and calculate Cohen's kappa
for complete categorical ratings where feasible. Do not calculate agreement
before both independent rating sets exist.
