# Flagged Question Review

All proposed revisions remain pending independent expert review.

## Q003

### Current stem
Đoạn HTML sau thiếu gì để parser xử lý đúng ký tự tiếng Việt?
```html
<!DOCTYPE html>
<html>
  <head><title>Xin chào</title></head>
  <body>Chào bạn</body>
</html>
```

### Current correct answer
`A`: `<meta charset="UTF-8">` trong `<head>`

### Current concept
1: HTML document structure

### Issue
The original wording implies that an HTML meta element is the only way to declare encoding; an HTTP Content-Type charset can also define it.

### Technical verification
A meta charset is the document-level UTF-8 declaration when the HTTP response does not already provide a charset.

### Proposed revision
Giả sử HTTP response không khai báo charset, khai báo nào trong `<head>` đặt encoding UTF-8 cho tài liệu HTML?

### Correct answer after revision
`B`: `<meta charset="UTF-8">`

### Concept mapping after revision
Unchanged: [1] (HTML document structure).

### Difficulty after revision
Unchanged intended difficulty: `medium`; pending expert review.

### Rationale
A meta charset is the document-level UTF-8 declaration when the HTTP response does not already provide a charset.

## Q011

### Current stem
Loại input nào buộc trình duyệt mobile hiển thị bàn phím số?

### Current correct answer
`B`: `<input type="number">`

### Current concept
3: Forms & input types

### Issue
The word 'forces' overstates platform behavior; input type provides semantics and commonly influences the mobile keyboard but does not guarantee a particular UI.

### Technical verification
`type=number` provides numeric input semantics and commonly prompts a numeric keypad; `inputmode` may further influence keyboard choice.

### Proposed revision
Loại input nào cung cấp ngữ nghĩa nhập số và thường gợi ý bàn phím số trên thiết bị di động?

### Correct answer after revision
`A`: `<input type="number">`

### Concept mapping after revision
Unchanged: [3] (Forms & input types).

### Difficulty after revision
Unchanged intended difficulty: `easy`; pending expert review.

### Rationale
`type=number` provides numeric input semantics and commonly prompts a numeric keypad; `inputmode` may further influence keyboard choice.

## Q052

### Current stem
Breakpoint cho tablet thường được viết bằng media query nào?

### Current correct answer
`A`: `@media (min-width: 768px) { ... }`

### Current concept
11: Responsive design

### Issue
There is no universal tablet breakpoint, so asking for the usual tablet value makes the answer framework- and design-dependent.

### Technical verification
A media query is correct only relative to an explicit design requirement such as a 768 CSS-pixel minimum width.

### Proposed revision
Thiết kế mobile-first yêu cầu áp dụng layout mới khi viewport rộng từ 768 CSS pixel. Media query nào đúng?

### Correct answer after revision
`D`: `@media (min-width: 768px) { ... }`

### Concept mapping after revision
Unchanged: [11] (Responsive design).

### Difficulty after revision
Unchanged intended difficulty: `easy`; pending expert review.

### Rationale
A media query is correct only relative to an explicit design requirement such as a 768 CSS-pixel minimum width.

## Q060

### Current stem
Bug: team đã dùng `!important` ở `.legacy-red { color: red !important; }`, giờ cần override thành xanh. Cách tốt nhất?

### Current correct answer
`A`: Viết lại rule khác với specificity cao hơn có kèm `!important`, hoặc tốt hơn, refactor bỏ `!important`

### Current concept
12: Specificity & cascade

### Issue
The original correct option combines two remedies and the phrase 'best approach' is ambiguous about immediate override versus maintainable repair.

### Technical verification
A stylesheet `!important` declaration beats a normal inline declaration; removing the unnecessary important rule and restoring a controlled cascade is the maintainable repair.

### Proposed revision
Một rule legacy dùng `.legacy-red { color: red !important; }`. Cách sửa bền vững nhất để component hiển thị màu xanh là gì?

### Correct answer after revision
`B`: Refactor bỏ `!important` không cần thiết và định nghĩa lại cascade có chủ đích

### Concept mapping after revision
Unchanged: [12] (Specificity & cascade).

### Difficulty after revision
Unchanged intended difficulty: `medium`; pending expert review.

### Rationale
A stylesheet `!important` declaration beats a normal inline declaration; removing the unnecessary important rule and restoring a controlled cascade is the maintainable repair.

## Q065

### Current stem
Nên dùng đơn vị nào cho `border`?

### Current correct answer
`A`: `px` (cố định, không bị scale theo font)

### Current concept
13: CSS units & sizing

### Issue
No CSS length unit is universally best for every border; the original question omitted the design requirement.

### Technical verification
For a border intended to remain one CSS pixel and not scale with font size, `px` directly expresses that requirement.

### Proposed revision
Thiết kế yêu cầu border luôn dày đúng 1 CSS pixel và không scale theo font. Đơn vị nào diễn đạt trực tiếp nhất?

### Correct answer after revision
`B`: `px`

### Concept mapping after revision
Unchanged: [13] (CSS units & sizing).

### Difficulty after revision
Unchanged intended difficulty: `medium`; pending expert review.

### Rationale
For a border intended to remain one CSS pixel and not scale with font size, `px` directly expresses that requirement.

## Q076

### Current stem
Output của `[] + {}` và `{} + []` trong trình duyệt là?

### Current correct answer
`A`: `"[object Object]"` và `0`

### Current concept
15: Data types & coercion

### Issue
The result of a leading `{}` is grammar-context dependent; the original browser wording does not specify statement versus expression context.

### Technical verification
On the right-hand side of an assignment, both `{}` values are parsed as object literals and string coercion produces `[object Object]`.

### Proposed revision
Trong đoạn code sau, output là gì?
```js
const first = [] + {};
const second = {} + [];
console.log(first, second);
```

### Correct answer after revision
`C`: `"[object Object]"` và `"[object Object]"`

### Concept mapping after revision
Unchanged: [15] (Data types & coercion).

### Difficulty after revision
Unchanged intended difficulty: `hard`; pending expert review.

### Rationale
On the right-hand side of an assignment, both `{}` values are parsed as object literals and string coercion produces `[object Object]`.

## Q102

### Current stem
Bug: file `a.js` `export const x = 1;` → sửa thành `export const x = 2;`, browser vẫn nhận `x = 1`. Lý do thường gặp nhất?

### Current correct answer
`A`: ES module bị cache ở browser/build — cần cache-bust hoặc rebuild bundle

### Current concept
20: Modular JavaScript

### Issue
The phrase 'most common cause' is not verifiable without a stated cache configuration or build context.

### Technical verification
A reused cached module response deterministically explains seeing the previous exported value when the URL is unchanged.

### Proposed revision
`/a.js` được trả với cache lifetime dài. Source đã đổi `x` từ 1 thành 2 nhưng URL import không đổi và browser reuse cached response. Vì sao app vẫn thấy `x = 1`?

### Correct answer after revision
`A`: Browser đang dùng response module đã cache; cần deploy đúng artifact và cache-bust/version URL

### Concept mapping after revision
Unchanged: [20] (Modular JavaScript).

### Difficulty after revision
Unchanged intended difficulty: `hard`; pending expert review.

### Rationale
A reused cached module response deterministically explains seeing the previous exported value when the URL is unchanged.

## Q119

### Current stem
`localStorage` có giới hạn gì?

### Current correct answer
`A`: Chỉ lưu string, khoảng 5MB/origin, đồng bộ (blocking)

### Current concept
24: Browser APIs basics

### Issue
A fixed 5 MB quota is not guaranteed across browsers, devices, or storage policies.

### Technical verification
Web Storage is synchronous, stores string values, and has an implementation-dependent per-origin quota.

### Proposed revision
Mô tả nào đúng nhất về `localStorage`?

### Correct answer after revision
`B`: API đồng bộ, lưu key/value dạng string, quota theo origin phụ thuộc trình duyệt

### Concept mapping after revision
Unchanged: [24] (Browser APIs basics).

### Difficulty after revision
Unchanged intended difficulty: `medium`; pending expert review.

### Rationale
Web Storage is synchronous, stores string values, and has an implementation-dependent per-origin quota.

## Q126

### Current stem
Bug: vòng lặp nặng block UI. Fix đơn giản nhất là?

### Current correct answer
`A`: Chia việc thành các chunk và yield cho event loop (`setTimeout(chunk, 0)` hoặc `requestIdleCallback`)

### Current concept
25: Call stack & event loop

### Issue
The original 'simplest fix' mixes APIs and does not state whether workers are allowed; `requestIdleCallback` also has availability constraints.

### Technical verification
When remaining on the main thread, bounded chunks that yield between tasks improve responsiveness; CPU-heavy production work may belong in a Worker.

### Proposed revision
Không dùng Web Worker, cách nào giúp vòng lặp lớn trên main thread bớt khóa UI?

### Correct answer after revision
`C`: Chia thành chunk nhỏ và schedule chunk kế tiếp để trả quyền điều khiển cho event loop

### Concept mapping after revision
Unchanged: [25] (Call stack & event loop).

### Difficulty after revision
Unchanged intended difficulty: `medium`; pending expert review.

### Rationale
When remaining on the main thread, bounded chunks that yield between tasks improve responsiveness; CPU-heavy production work may belong in a Worker.

## Q136

### Current stem
Đoạn code sau sai ở đâu?
```js
function getData() {
  return new Promise((resolve, reject) => {
    try {
      const v = JSON.parse(raw);
      resolve(v);
    } catch (e) {
      throw e; // nhằm ném lỗi ra ngoài
    }
  });
}
```

### Current correct answer
`A`: Phải gọi `reject(e)` thay vì `throw e` bên trong executor — nhưng thực tế executor có tự chụp throw sync thành reject, nên cả hai đều chạy (trong micro-case này)

### Current concept
26: Promises

### Issue
The original answer says `reject(e)` is required while also acknowledging that a synchronous throw in the Promise executor already rejects the Promise.

### Technical verification
The Promise constructor catches a synchronous exception thrown by its executor and rejects the created Promise with that exception.

### Proposed revision
Trong code sau, nếu `JSON.parse(raw)` ném lỗi đồng bộ thì Promise được trả về sẽ ở trạng thái nào?
```js
function getData() {
  return new Promise((resolve) => {
    const value = JSON.parse(raw);
    resolve(value);
  });
}
```

### Correct answer after revision
`D`: Promise tự động bị reject với lỗi đó vì throw đồng bộ trong executor được Promise constructor bắt

### Concept mapping after revision
Unchanged: [26] (Promises).

### Difficulty after revision
Unchanged intended difficulty: `hard`; pending expert review.

### Rationale
The Promise constructor catches a synchronous exception thrown by its executor and rejects the created Promise with that exception.

## Q143

### Current stem
Khi nào KHÔNG nên dùng async/await?

### Current correct answer
`A`: Khi bạn cần ghép/biến đổi Promise ở top-level không cần block (ví dụ `fetch().then(r => r.json())` trong biểu thức)

### Current concept
27: async/await

### Issue
Async-await does not block the JavaScript thread while awaiting; the original answer incorrectly contrasts `.then` with blocking behavior and asks a subjective 'should not use' question.

### Technical verification
Both promise chains and async-await are non-blocking abstractions; style choice depends on control flow and readability.

### Proposed revision
Trường hợp nào một Promise chain ngắn có thể rõ ràng tương đương hoặc hơn `async/await`?

### Correct answer after revision
`D`: Một phép biến đổi ngắn như `fetch(url).then(r => r.json())` không cần nhiều bước tuần tự

### Concept mapping after revision
Unchanged: [27] (async/await).

### Difficulty after revision
Unchanged intended difficulty: `hard`; pending expert review.

### Rationale
Both promise chains and async-await are non-blocking abstractions; style choice depends on control flow and readability.

## Q150

### Current stem
Retry với exponential backoff cho fetch nên tránh điều gì?

### Current correct answer
`A`: Retry trên lỗi 4xx do client (400, 401, 404…) — chúng sẽ không tự khỏi và gây tốn tài nguyên

### Current concept
28: Fetch API

### Issue
Not every 4xx response is permanently non-retryable; for example 408 and 429 can be transient and 429 may provide Retry-After.

### Technical verification
Automatic retries should distinguish transient failures from non-transient client errors and honor server retry guidance.

### Proposed revision
Khi thiết kế exponential backoff cho Fetch, hành vi nào nên tránh?

### Correct answer after revision
`A`: Tự động retry lỗi client không tạm thời như 400/401/403/404 khi request không thay đổi

### Concept mapping after revision
Unchanged: [28] (Fetch API).

### Difficulty after revision
Unchanged intended difficulty: `hard`; pending expert review.

### Rationale
Automatic retries should distinguish transient failures from non-transient client errors and honor server retry guidance.
