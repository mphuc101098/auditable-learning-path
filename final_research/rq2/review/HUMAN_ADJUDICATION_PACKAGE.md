# RQ2 Human Adjudication Package

Status: **WAITING FOR HUMAN ADJUDICATION**

This package is self-contained. Review the cases below, then record the
same decisions in `adjudication_decisions.csv`. Do not edit either raw
reviewer's file and do not rewrite questions that learners already answered.

## Gate Summary

- Focused cases: 10
- Unique historical questions: 7
- Unique graph edges: 3
- Difficulty used in final RQ2 computation: NO
- Difficulty disagreements excluded from this gate: 81
- Final RQ2 authorized: NO

## Allowed Human Decisions

- `ACCEPT_REVIEWER_1`
- `ACCEPT_REVIEWER_2`
- `REVISE`
- `REMOVE`
- `THIRD_EXPERT`

## Allowed Research Actions

Historical-question cases:

- `KEEP_HISTORICAL`
- `RETAIN_WITH_LIMITATION`
- `EXCLUDE_FROM_FINAL_SCORING`
- `CORRECT_MAPPING_BEFORE_FREEZE`
- `RESCORE_FROM_RAW_OPTIONS`
- `THIRD_EXPERT`

Graph cases:

- `KEEP_HISTORICAL`
- `REVISE`
- `REMOVE`
- `THIRD_EXPERT`

## Focused Cases

### Case 1: Question Q005

- Disagreement dimensions: `concept_mapping`
- Severity: **CRITICAL**
- Question stem:

````text
Trình duyệt sẽ tạo DOM node cho thẻ nào từ đoạn sau?
<p>Hi</p>
````

- All answer options:

````text
A: Không tạo node nào
B: 1 node <p>
. 2 node <p>
. Tạo node <div>
````

- Current correct answer: `B: 1 node <p>`
- Current concept mapping: `1`
- Reviewer 1 judgment: `concept_mapping=Correct`
- Reviewer 1 comment: Tests understanding of DOM element node creation from HTML markup.
- Reviewer 2 judgment: `concept_mapping=Partially aligned`
- Reviewer 2 comment: Đáp án B đúng (trình duyệt tạo 1 node <p>); ngoài ra còn tạo Text node 'Hi' nhưng không nằm trong các phương án. Nội dung thiên về kết quả DOM parsing - gắn concept C21 (DOM tree & traversal) hợp lý hơn C01.
- Algorithmic/research impact: Directly changes response-to-concept evidence, mastery, weak concepts, root gaps, and generated paths.
- Human decision question: **Which concept does this exact historical item measure, and must its mapping change before freeze?**
- Allowed decision values: `ACCEPT_REVIEWER_1`, `ACCEPT_REVIEWER_2`, `REVISE`, `REMOVE`, `THIRD_EXPERT`
- Allowed research actions: `KEEP_HISTORICAL`, `RETAIN_WITH_LIMITATION`, `EXCLUDE_FROM_FINAL_SCORING`, `CORRECT_MAPPING_BEFORE_FREEZE`, `RESCORE_FROM_RAW_OPTIONS`, `THIRD_EXPERT`

### Case 2: Question Q017

- Disagreement dimensions: `ambiguity`
- Severity: **NON_GATING**
- Question stem:

````text
Cách nào liên kết label với input đúng chuẩn?
````

- All answer options:

````text
A: <label for='email'>Email</label><input id='email'>
B: <input><label>Email</label>
. <label>Email<input></label> (không có id)
. <label id='email'>Email</label><input>
````

- Current correct answer: `A: <label for='email'>Email</label><input id='email'>`
- Current concept mapping: `4`
- Reviewer 1 judgment: `ambiguity=Clear`
- Reviewer 1 comment: Item correctly measures concept 4. Keyed answer is technically sound.
- Reviewer 2 judgment: `ambiguity=Minor ambiguity`
- Reviewer 2 comment: Đáp án A đúng chuẩn; tuy nhiên phương án C (label bọc input - implicit association) cũng hợp lệ theo HTML5 nên câu có thể gây lưỡng nghĩa với thí sinh nắm vững spec.
- Algorithmic/research impact: May weaken instrument validity or require retaining/excluding the historical item with an explicit limitation.
- Human decision question: **Does the wording permit more than one defensible answer or materially impair validity?**
- Allowed decision values: `ACCEPT_REVIEWER_1`, `ACCEPT_REVIEWER_2`, `REVISE`, `REMOVE`, `THIRD_EXPERT`
- Allowed research actions: `KEEP_HISTORICAL`, `RETAIN_WITH_LIMITATION`, `EXCLUDE_FROM_FINAL_SCORING`, `CORRECT_MAPPING_BEFORE_FREEZE`, `RESCORE_FROM_RAW_OPTIONS`, `THIRD_EXPERT`

### Case 3: Question Q026

- Disagreement dimensions: `technical_correctness`
- Severity: **CRITICAL**
- Question stem:

````text
Đoạn nào sai do thiếu đóng thẻ?
<ul><li>A<li>B</ul>
````

- All answer options:

````text
A: Thiếu <script>
B: Thiếu <head>
. Thiếu <meta>
. Thiếu </li> cho mỗi <li>
````

- Current correct answer: `. Thiếu </li> cho mỗi <li>`
- Current concept mapping: `6`
- Reviewer 1 judgment: `technical_correctness=Correct`
- Reviewer 1 comment: HTML5 parser allows omitting </li> tag, though omitting violates strict nesting best practices and validator standards.
- Reviewer 2 judgment: `technical_correctness=Needs revision`
- Reviewer 2 comment: Tiền đề chưa chính xác về mặt kỹ thuật: end tag </li> là optional trong HTML5 nên <ul><li>A<li>B</ul> vẫn hợp lệ theo spec và W3C validator không báo lỗi. Đề xuất dùng thẻ có end tag bắt buộc (ví dụ <div>) hoặc đổi cách diễn đạt.
- Algorithmic/research impact: May invalidate item scoring and downstream mastery evidence.
- Human decision question: **Is the keyed answer technically correct for the exact historical stem and options?**
- Allowed decision values: `ACCEPT_REVIEWER_1`, `ACCEPT_REVIEWER_2`, `REVISE`, `REMOVE`, `THIRD_EXPERT`
- Allowed research actions: `KEEP_HISTORICAL`, `RETAIN_WITH_LIMITATION`, `EXCLUDE_FROM_FINAL_SCORING`, `CORRECT_MAPPING_BEFORE_FREEZE`, `RESCORE_FROM_RAW_OPTIONS`, `THIRD_EXPERT`

### Case 4: Question Q059

- Disagreement dimensions: `ambiguity`
- Severity: **NON_GATING**
- Question stem:

````text
!important nên dùng thế nào?
````

- All answer options:

````text
A: Chỉ dùng khi thật cần và có kiểm soát, tránh lạm dụng
B: Dùng cho mọi rule
. Chỉ dùng trong HTML
. Không bao giờ dùng
````

- Current correct answer: `A: Chỉ dùng khi thật cần và có kiểm soát, tránh lạm dụng`
- Current concept mapping: `12`
- Reviewer 1 judgment: `ambiguity=Clear`
- Reviewer 1 comment: Item correctly measures concept 12. Keyed answer is technically sound.
- Reviewer 2 judgment: `ambiguity=Minor ambiguity`
- Reviewer 2 comment: Câu hỏi chuẩn mực (best practice); đáp án A là khuyến nghị chuẩn nhưng quan điểm 'không bao giờ dùng' cũng có thể chấp nhận được.
- Algorithmic/research impact: May weaken instrument validity or require retaining/excluding the historical item with an explicit limitation.
- Human decision question: **Does the wording permit more than one defensible answer or materially impair validity?**
- Allowed decision values: `ACCEPT_REVIEWER_1`, `ACCEPT_REVIEWER_2`, `REVISE`, `REMOVE`, `THIRD_EXPERT`
- Allowed research actions: `KEEP_HISTORICAL`, `RETAIN_WITH_LIMITATION`, `EXCLUDE_FROM_FINAL_SCORING`, `CORRECT_MAPPING_BEFORE_FREEZE`, `RESCORE_FROM_RAW_OPTIONS`, `THIRD_EXPERT`

### Case 5: Question Q061

- Disagreement dimensions: `ambiguity`
- Severity: **NON_GATING**
- Question stem:

````text
!important nên dùng thế nào?
````

- All answer options:

````text
A: Chỉ dùng khi thật cần và có kiểm soát, tránh lạm dụng
B: Không bao giờ dùng
. Dùng cho mọi rule
. Chỉ dùng trong HTML
````

- Current correct answer: `A: Chỉ dùng khi thật cần và có kiểm soát, tránh lạm dụng`
- Current concept mapping: `12`
- Reviewer 1 judgment: `ambiguity=Clear`
- Reviewer 1 comment: Correct key; cognitive load is straightforward for concept 12.
- Reviewer 2 judgment: `ambiguity=Minor ambiguity`
- Reviewer 2 comment: Bản song song của Q059; xem nhận xét Q059 về tính chuẩn mực.
- Algorithmic/research impact: May weaken instrument validity or require retaining/excluding the historical item with an explicit limitation.
- Human decision question: **Does the wording permit more than one defensible answer or materially impair validity?**
- Allowed decision values: `ACCEPT_REVIEWER_1`, `ACCEPT_REVIEWER_2`, `REVISE`, `REMOVE`, `THIRD_EXPERT`
- Allowed research actions: `KEEP_HISTORICAL`, `RETAIN_WITH_LIMITATION`, `EXCLUDE_FROM_FINAL_SCORING`, `CORRECT_MAPPING_BEFORE_FREEZE`, `RESCORE_FROM_RAW_OPTIONS`, `THIRD_EXPERT`

### Case 6: Question Q062

- Disagreement dimensions: `ambiguity`
- Severity: **NON_GATING**
- Question stem:

````text
!important nên dùng thế nào?
````

- All answer options:

````text
A: Không bao giờ dùng
B: Chỉ dùng khi thật cần và có kiểm soát, tránh lạm dụng
. Dùng cho mọi rule
. Chỉ dùng trong HTML
````

- Current correct answer: `B: Chỉ dùng khi thật cần và có kiểm soát, tránh lạm dụng`
- Current concept mapping: `12`
- Reviewer 1 judgment: `ambiguity=Clear`
- Reviewer 1 comment: Item correctly measures concept 12. Keyed answer is technically sound.
- Reviewer 2 judgment: `ambiguity=Minor ambiguity`
- Reviewer 2 comment: Bản song song của Q059; xem nhận xét Q059 về tính chuẩn mực.
- Algorithmic/research impact: May weaken instrument validity or require retaining/excluding the historical item with an explicit limitation.
- Human decision question: **Does the wording permit more than one defensible answer or materially impair validity?**
- Allowed decision values: `ACCEPT_REVIEWER_1`, `ACCEPT_REVIEWER_2`, `REVISE`, `REMOVE`, `THIRD_EXPERT`
- Allowed research actions: `KEEP_HISTORICAL`, `RETAIN_WITH_LIMITATION`, `EXCLUDE_FROM_FINAL_SCORING`, `CORRECT_MAPPING_BEFORE_FREEZE`, `RESCORE_FROM_RAW_OPTIONS`, `THIRD_EXPERT`

### Case 7: Question Q125

- Disagreement dimensions: `concept_mapping`
- Severity: **CRITICAL**
- Question stem:

````text
setTimeout(fn,0) đưa fn vào đâu?
````

- All answer options:

````text
A: Task queue (macrotask)
B: Chạy ngay lập tức
. Microtask queue
. Render queue
````

- Current correct answer: `A: Task queue (macrotask)`
- Current concept mapping: `24`
- Reviewer 1 judgment: `concept_mapping=Correct`
- Reviewer 1 comment: Item correctly measures concept 24. Keyed answer is technically sound.
- Reviewer 2 judgment: `concept_mapping=Partially aligned`
- Reviewer 2 comment: Kiến thức được kiểm tra là cơ chế lập lịch của event loop (task queue/macrotask) - thuộc C25 (Call stack & event loop) hơn là C24 (Browser APIs).
- Algorithmic/research impact: Directly changes response-to-concept evidence, mastery, weak concepts, root gaps, and generated paths.
- Human decision question: **Which concept does this exact historical item measure, and must its mapping change before freeze?**
- Allowed decision values: `ACCEPT_REVIEWER_1`, `ACCEPT_REVIEWER_2`, `REVISE`, `REMOVE`, `THIRD_EXPERT`
- Allowed research actions: `KEEP_HISTORICAL`, `RETAIN_WITH_LIMITATION`, `EXCLUDE_FROM_FINAL_SCORING`, `CORRECT_MAPPING_BEFORE_FREEZE`, `RESCORE_FROM_RAW_OPTIONS`, `THIRD_EXPERT`

### Case 8: Prerequisite Edge P015

- Source concept -> target concept: `C12 Specificity & cascade -> C08 Display & positioning (prerequisite)`
- Relation type: `prerequisite`
- Current rationale: Computed display and position values cannot be reasoned about reliably until conflicting CSS declarations are resolved by the cascade.
- Reviewer 1 judgment: `Yes`
- Reviewer 1 comment: Valid pedagogical dependency in structured Web Dev curricula. Rationale holds well.
- Reviewer 2 judgment: `Partially / Context-dependent`
- Reviewer 2 comment: Dependency yếu: display/position có thể học mà không cần nắm sâu specificity; cascade chỉ ảnh hưởng khi có xung đột declaration.
- Severity: **CRITICAL**
- Possible effect on root gaps/path/metrics: Changes hard prerequisite closure, root-gap detection, topological ordering, priority prerequisite deficiency, generated paths, and graph metrics.
- Human decision question: **Must the source concept be learned before the target concept, or is this relationship context-dependent/non-prerequisite?**
- Allowed decision values: `ACCEPT_REVIEWER_1`, `ACCEPT_REVIEWER_2`, `REVISE`, `REMOVE`, `THIRD_EXPERT`
- Allowed research actions: `KEEP_HISTORICAL`, `REVISE`, `REMOVE`, `THIRD_EXPERT`

### Case 9: Prerequisite Edge P016

- Source concept -> target concept: `C14 Variables & scope -> C15 Data types & coercion (prerequisite)`
- Relation type: `prerequisite`
- Current rationale: Data-type and coercion behavior is observed through values bound to identifiers whose availability is controlled by scope.
- Reviewer 1 judgment: `Yes`
- Reviewer 1 comment: Valid pedagogical dependency in structured Web Dev curricula. Rationale holds well.
- Reviewer 2 judgment: `Partially / Context-dependent`
- Reviewer 2 comment: Chiều dependency có thể ngược: data types/coercion thường được học trước variables. Lý giải 'coercion quan sát qua biến có scope' khá gượng ép.
- Severity: **CRITICAL**
- Possible effect on root gaps/path/metrics: Changes hard prerequisite closure, root-gap detection, topological ordering, priority prerequisite deficiency, generated paths, and graph metrics.
- Human decision question: **Must the source concept be learned before the target concept, or is this relationship context-dependent/non-prerequisite?**
- Allowed decision values: `ACCEPT_REVIEWER_1`, `ACCEPT_REVIEWER_2`, `REVISE`, `REMOVE`, `THIRD_EXPERT`
- Allowed research actions: `KEEP_HISTORICAL`, `REVISE`, `REMOVE`, `THIRD_EXPERT`

### Case 10: Prerequisite Edge P027

- Source concept -> target concept: `C14 Variables & scope -> C21 DOM tree & traversal (prerequisite)`
- Relation type: `prerequisite`
- Current rationale: DOM traversal requires storing node references and collections in identifiers with predictable scope and lifetime.
- Reviewer 1 judgment: `Yes`
- Reviewer 1 comment: Strong pedagogical dependency: Variables & scope is foundational for mastering DOM tree & traversal.
- Reviewer 2 judgment: `Partially / Context-dependent`
- Reviewer 2 comment: Dependency yếu: DOM traversal cần lưu node reference vào biến nhưng không đòi hỏi hiểu sâu scope/lifetime; mức prerequisite hơi mạnh.
- Severity: **CRITICAL**
- Possible effect on root gaps/path/metrics: Changes hard prerequisite closure, root-gap detection, topological ordering, priority prerequisite deficiency, generated paths, and graph metrics.
- Human decision question: **Must the source concept be learned before the target concept, or is this relationship context-dependent/non-prerequisite?**
- Allowed decision values: `ACCEPT_REVIEWER_1`, `ACCEPT_REVIEWER_2`, `REVISE`, `REMOVE`, `THIRD_EXPERT`
- Allowed research actions: `KEEP_HISTORICAL`, `REVISE`, `REMOVE`, `THIRD_EXPERT`

## Completion Requirements

For every row in `adjudication_decisions.csv`, complete:

- `human_decision`
- `human_comment`
- `research_action`
- `adjudicator_id`
- `adjudication_date` in `YYYY-MM-DD` format

Use `THIRD_EXPERT` when a critical case cannot be resolved. Human
verification must complete before any instrument, graph, or protocol freeze.
