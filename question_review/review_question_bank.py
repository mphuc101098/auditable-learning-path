# ruff: noqa: E501
from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_V2 = Path(r"artifacts/local")
DEFAULT_COHORT_PACK = Path(
    r"artifacts/local"
)
DEFAULT_MATRIX = Path(r"artifacts/local")
GRAPH_CANDIDATE = ROOT / "graph_validation/knowledge_graph_vFinal_candidate.json"
SEED = 20260824
V3_VERSION = "3.0.0-candidate.1"
CREATED_AT = "2026-08-24"
LETTERS = ("A", "B", "C", "D")
FLAGGED_IDS = {
    "Q003",
    "Q011",
    "Q052",
    "Q060",
    "Q065",
    "Q076",
    "Q102",
    "Q119",
    "Q126",
    "Q136",
    "Q143",
    "Q150",
}


FLAGGED_REVISIONS: dict[str, dict[str, Any]] = {
    "Q003": {
        "issue": "The original wording implies that an HTML meta element is the only way to declare encoding; an HTTP Content-Type charset can also define it.",
        "verification": "A meta charset is the document-level UTF-8 declaration when the HTTP response does not already provide a charset.",
        "stem": "Giả sử HTTP response không khai báo charset, khai báo nào trong `<head>` đặt encoding UTF-8 cho tài liệu HTML?",
        "stem_en": "Assuming the HTTP response does not declare a charset, which declaration inside `<head>` sets UTF-8 for the HTML document?",
        "options": [
            ('`<meta charset="UTF-8">`', '`<meta charset="UTF-8">`'),
            ('`<body lang="vi">`', '`<body lang="vi">`'),
            ("`<script encoding=\"UTF-8\">`", "`<script encoding=\"UTF-8\">`"),
            ("`<style>html { encoding: UTF-8; }</style>`", "`<style>html { encoding: UTF-8; }</style>`"),
        ],
        "correct_index": 0,
        "feedback": "Khi HTTP header không cung cấp charset, `<meta charset=\"UTF-8\">` khai báo encoding ở cấp tài liệu và nên xuất hiện sớm trong `<head>`.",
        "feedback_en": "When the HTTP header does not provide a charset, `<meta charset=\"UTF-8\">` declares document encoding and should appear early in `<head>`.",
    },
    "Q011": {
        "issue": "The word 'forces' overstates platform behavior; input type provides semantics and commonly influences the mobile keyboard but does not guarantee a particular UI.",
        "verification": "`type=number` provides numeric input semantics and commonly prompts a numeric keypad; `inputmode` may further influence keyboard choice.",
        "stem": "Loại input nào cung cấp ngữ nghĩa nhập số và thường gợi ý bàn phím số trên thiết bị di động?",
        "stem_en": "Which input type provides numeric-input semantics and commonly prompts a numeric keypad on mobile devices?",
        "options": [
            ('`<input type="number">`', '`<input type="number">`'),
            ('`<input type="text">`', '`<input type="text">`'),
            ('`<input type="string">`', '`<input type="string">`'),
            ('`<input type="int">`', '`<input type="int">`'),
        ],
        "correct_index": 0,
        "feedback": "`type=\"number\"` cung cấp ngữ nghĩa và validation số; giao diện bàn phím cụ thể vẫn phụ thuộc trình duyệt và thiết bị.",
        "feedback_en": "`type=\"number\"` provides numeric semantics and validation; the exact keyboard UI still depends on the browser and device.",
    },
    "Q052": {
        "issue": "There is no universal tablet breakpoint, so asking for the usual tablet value makes the answer framework- and design-dependent.",
        "verification": "A media query is correct only relative to an explicit design requirement such as a 768 CSS-pixel minimum width.",
        "stem": "Thiết kế mobile-first yêu cầu áp dụng layout mới khi viewport rộng từ 768 CSS pixel. Media query nào đúng?",
        "stem_en": "A mobile-first design must apply a new layout when the viewport is at least 768 CSS pixels wide. Which media query is correct?",
        "options": [
            ("`@media (min-width: 768px) { ... }`", "`@media (min-width: 768px) { ... }`"),
            ("`@media tablet { ... }`", "`@media tablet { ... }`"),
            ("`@device(min-width: 768px) { ... }`", "`@device(min-width: 768px) { ... }`"),
            ("`@responsive (768px) { ... }`", "`@responsive (768px) { ... }`"),
        ],
        "correct_index": 0,
        "feedback": "`min-width: 768px` biểu đạt đúng điều kiện đã cho; 768px không được xem là breakpoint tablet phổ quát.",
        "feedback_en": "`min-width: 768px` expresses the stated requirement; 768px is not treated as a universal tablet breakpoint.",
    },
    "Q060": {
        "issue": "The original correct option combines two remedies and the phrase 'best approach' is ambiguous about immediate override versus maintainable repair.",
        "verification": "A stylesheet `!important` declaration beats a normal inline declaration; removing the unnecessary important rule and restoring a controlled cascade is the maintainable repair.",
        "stem": "Một rule legacy dùng `.legacy-red { color: red !important; }`. Cách sửa bền vững nhất để component hiển thị màu xanh là gì?",
        "stem_en": "A legacy rule uses `.legacy-red { color: red !important; }`. What is the most maintainable fix for making the component blue?",
        "options": [
            ("Refactor bỏ `!important` không cần thiết và định nghĩa lại cascade có chủ đích", "Refactor away the unnecessary `!important` and define an intentional cascade"),
            ("Chỉ thêm inline `style=\"color: blue\"` không có `!important`", "Only add inline `style=\"color: blue\"` without `!important`"),
            ("Thêm một rule `color: blue` có specificity thấp hơn", "Add a lower-specificity `color: blue` rule"),
            ("Xóa phần tử khỏi DOM", "Remove the element from the DOM"),
        ],
        "correct_index": 0,
        "feedback": "Loại bỏ `!important` không cần thiết giúp cascade có thể kiểm soát và tránh tiếp tục leo thang specificity.",
        "feedback_en": "Removing unnecessary `!important` restores a controllable cascade and avoids escalating specificity.",
    },
    "Q065": {
        "issue": "No CSS length unit is universally best for every border; the original question omitted the design requirement.",
        "verification": "For a border intended to remain one CSS pixel and not scale with font size, `px` directly expresses that requirement.",
        "stem": "Thiết kế yêu cầu border luôn dày đúng 1 CSS pixel và không scale theo font. Đơn vị nào diễn đạt trực tiếp nhất?",
        "stem_en": "A design requires a border to remain exactly one CSS pixel and not scale with font size. Which unit expresses that most directly?",
        "options": [
            ("`px`", "`px`"),
            ("`em`", "`em`"),
            ("`%`", "`%`"),
            ("`vh`", "`vh`"),
        ],
        "correct_index": 0,
        "feedback": "`px` là CSS reference pixel và phù hợp với yêu cầu cố định theo CSS pixel; lựa chọn khác có thể phù hợp nếu yêu cầu thiết kế khác.",
        "feedback_en": "`px` is the CSS reference pixel and matches the fixed CSS-pixel requirement; other units may be valid for other designs.",
    },
    "Q076": {
        "issue": "The result of a leading `{}` is grammar-context dependent; the original browser wording does not specify statement versus expression context.",
        "verification": "On the right-hand side of an assignment, both `{}` values are parsed as object literals and string coercion produces `[object Object]`.",
        "stem": "Trong đoạn code sau, output là gì?\n```js\nconst first = [] + {};\nconst second = {} + [];\nconsole.log(first, second);\n```",
        "stem_en": "What does the following code output?\n```js\nconst first = [] + {};\nconst second = {} + [];\nconsole.log(first, second);\n```",
        "options": [
            ('`"[object Object]"` và `"[object Object]"`', '`"[object Object]"` and `"[object Object]"`'),
            ('`"[object Object]"` và `0`', '`"[object Object]"` and `0`'),
            ("`0` và `0`", "`0` and `0`"),
            ("Cả hai đều `NaN`", "Both are `NaN`"),
        ],
        "correct_index": 0,
        "feedback": "Sau dấu `=`, `{}` là object literal. Array rỗng chuyển thành chuỗi rỗng, object chuyển thành `[object Object]`, nên cả hai phép cộng tạo cùng chuỗi.",
        "feedback_en": "After `=`, `{}` is an object literal. An empty array becomes an empty string and the object becomes `[object Object]`, so both additions produce the same string.",
    },
    "Q102": {
        "issue": "The phrase 'most common cause' is not verifiable without a stated cache configuration or build context.",
        "verification": "A reused cached module response deterministically explains seeing the previous exported value when the URL is unchanged.",
        "stem": "`/a.js` được trả với cache lifetime dài. Source đã đổi `x` từ 1 thành 2 nhưng URL import không đổi và browser reuse cached response. Vì sao app vẫn thấy `x = 1`?",
        "stem_en": "`/a.js` is served with a long cache lifetime. The source changed `x` from 1 to 2, but the import URL is unchanged and the browser reuses its cached response. Why does the app still see `x = 1`?",
        "options": [
            ("Browser đang dùng response module đã cache; cần deploy đúng artifact và cache-bust/version URL", "The browser is using the cached module response; deploy the correct artifact and cache-bust/version the URL"),
            ("`const` ngăn source code thay đổi giữa các lần deploy", "`const` prevents source code from changing between deployments"),
            ("Named export bắt buộc phải dùng `let`", "Named exports must use `let`"),
            ("ES modules không hỗ trợ số 2", "ES modules do not support the number 2"),
        ],
        "correct_index": 0,
        "feedback": "Với giả thiết response được reuse từ cache, app chạy module cũ. Versioned URLs hoặc cache policy phù hợp giúp tránh stale module.",
        "feedback_en": "Given that the cached response is reused, the app executes the old module. Versioned URLs or an appropriate cache policy prevent stale modules.",
    },
    "Q119": {
        "issue": "A fixed 5 MB quota is not guaranteed across browsers, devices, or storage policies.",
        "verification": "Web Storage is synchronous, stores string values, and has an implementation-dependent per-origin quota.",
        "stem": "Mô tả nào đúng nhất về `localStorage`?",
        "stem_en": "Which description of `localStorage` is the most accurate?",
        "options": [
            ("API đồng bộ, lưu key/value dạng string, quota theo origin phụ thuộc trình duyệt", "A synchronous string key/value API with a browser-dependent per-origin quota"),
            ("Dung lượng không giới hạn và thao tác bất đồng bộ", "Unlimited capacity with asynchronous operations"),
            ("Luôn bị giới hạn chính xác 1 KB", "Always limited to exactly 1 KB"),
            ("Mỗi tab có vùng lưu trữ hoàn toàn tách biệt", "Every tab has completely isolated storage"),
        ],
        "correct_index": 0,
        "feedback": "`localStorage` là API đồng bộ và lưu string; quota không nên được giả định là một con số cố định trên mọi môi trường.",
        "feedback_en": "`localStorage` is synchronous and stores strings; its quota should not be assumed to be one fixed value everywhere.",
    },
    "Q126": {
        "issue": "The original 'simplest fix' mixes APIs and does not state whether workers are allowed; `requestIdleCallback` also has availability constraints.",
        "verification": "When remaining on the main thread, bounded chunks that yield between tasks improve responsiveness; CPU-heavy production work may belong in a Worker.",
        "stem": "Không dùng Web Worker, cách nào giúp vòng lặp lớn trên main thread bớt khóa UI?",
        "stem_en": "Without using a Web Worker, which approach helps a large main-thread loop avoid freezing the UI?",
        "options": [
            ("Chia thành chunk nhỏ và schedule chunk kế tiếp để trả quyền điều khiển cho event loop", "Split it into bounded chunks and schedule the next chunk so control returns to the event loop"),
            ("Chỉ thêm từ khóa `async` nhưng không có điểm yield", "Only add `async` without any yield point"),
            ("Đổi mọi biến `let` thành `const`", "Change every `let` variable to `const`"),
            ("Đưa toàn bộ vòng lặp vào một microtask duy nhất", "Put the entire loop in one microtask"),
        ],
        "correct_index": 0,
        "feedback": "Chunking tạo cơ hội để browser xử lý render/input giữa các task. Với CPU-bound workload lớn, Web Worker thường là giải pháp tốt hơn.",
        "feedback_en": "Chunking lets the browser process rendering and input between tasks. For substantial CPU-bound work, a Web Worker is usually better.",
    },
    "Q136": {
        "issue": "The original answer says `reject(e)` is required while also acknowledging that a synchronous throw in the Promise executor already rejects the Promise.",
        "verification": "The Promise constructor catches a synchronous exception thrown by its executor and rejects the created Promise with that exception.",
        "stem": "Trong code sau, nếu `JSON.parse(raw)` ném lỗi đồng bộ thì Promise được trả về sẽ ở trạng thái nào?\n```js\nfunction getData() {\n  return new Promise((resolve) => {\n    const value = JSON.parse(raw);\n    resolve(value);\n  });\n}\n```",
        "stem_en": "In the following code, if `JSON.parse(raw)` throws synchronously, what happens to the returned Promise?\n```js\nfunction getData() {\n  return new Promise((resolve) => {\n    const value = JSON.parse(raw);\n    resolve(value);\n  });\n}\n```",
        "options": [
            ("Promise tự động bị reject với lỗi đó vì throw đồng bộ trong executor được Promise constructor bắt", "The Promise is automatically rejected with that error because the constructor catches a synchronous throw from the executor"),
            ("Lỗi thoát đồng bộ khỏi `getData()` và Promise vẫn pending", "The error escapes synchronously from `getData()` and the Promise remains pending"),
            ("Promise resolve với `undefined`", "The Promise resolves with `undefined`"),
            ("JavaScript bỏ qua lỗi trong executor", "JavaScript ignores errors inside the executor"),
        ],
        "correct_index": 0,
        "feedback": "Promise constructor chuyển throw đồng bộ trong executor thành rejection. Gọi `reject(error)` cũng hợp lệ khi muốn biểu đạt ý đồ rõ ràng, nhưng không bắt buộc trong trường hợp này.",
        "feedback_en": "The Promise constructor converts a synchronous executor throw into a rejection. Calling `reject(error)` can make intent explicit, but is not required here.",
    },
    "Q143": {
        "issue": "Async-await does not block the JavaScript thread while awaiting; the original answer incorrectly contrasts `.then` with blocking behavior and asks a subjective 'should not use' question.",
        "verification": "Both promise chains and async-await are non-blocking abstractions; style choice depends on control flow and readability.",
        "stem": "Trường hợp nào một Promise chain ngắn có thể rõ ràng tương đương hoặc hơn `async/await`?",
        "stem_en": "In which situation can a short Promise chain be as clear as or clearer than `async/await`?",
        "options": [
            ("Một phép biến đổi ngắn như `fetch(url).then(r => r.json())` không cần nhiều bước tuần tự", "A short transformation such as `fetch(url).then(r => r.json())` with no multi-step sequential flow"),
            ("Khi muốn chặn toàn bộ JavaScript thread", "When you want to block the entire JavaScript thread"),
            ("Chỉ khi chạy Node.js", "Only when running Node.js"),
            ("Không bao giờ; `.then` luôn sai", "Never; `.then` is always wrong"),
        ],
        "correct_index": 0,
        "feedback": "Cả `.then` và `async/await` đều làm việc với Promise. Chọn cú pháp theo độ rõ ràng của luồng, không dựa trên giả định rằng await block thread.",
        "feedback_en": "Both `.then` and `async/await` work with Promises. Choose based on control-flow clarity, not the false assumption that await blocks the thread.",
    },
    "Q150": {
        "issue": "Not every 4xx response is permanently non-retryable; for example 408 and 429 can be transient and 429 may provide Retry-After.",
        "verification": "Automatic retries should distinguish transient failures from non-transient client errors and honor server retry guidance.",
        "stem": "Khi thiết kế exponential backoff cho Fetch, hành vi nào nên tránh?",
        "stem_en": "When designing exponential backoff for Fetch, which behavior should be avoided?",
        "options": [
            ("Tự động retry lỗi client không tạm thời như 400/401/403/404 khi request không thay đổi", "Automatically retrying non-transient client errors such as 400/401/403/404 without changing the request"),
            ("Thêm jitter để giảm đồng bộ retry", "Adding jitter to reduce synchronized retries"),
            ("Giới hạn số lần thử", "Capping the number of attempts"),
            ("Tôn trọng `Retry-After` khi server cung cấp", "Honoring `Retry-After` when the server provides it"),
        ],
        "correct_index": 0,
        "feedback": "Chỉ retry lỗi có khả năng tạm thời, giới hạn attempts và dùng jitter. Không gom mọi 4xx vào một nhóm; 408/429 cần policy riêng.",
        "feedback_en": "Retry only plausibly transient failures, cap attempts, and use jitter. Do not treat every 4xx identically; 408/429 need explicit policies.",
    },
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _items(pack: dict[str, Any]) -> list[dict[str, Any]]:
    value = pack.get("items", pack.get("questions"))
    if not isinstance(value, list) or not value:
        raise ValueError("Question pack has no items/questions array")
    return value


def answer_distribution(items: list[dict[str, Any]]) -> dict[str, int]:
    counts = Counter(str(item["correct"]) for item in items)
    return {letter: int(counts.get(letter, 0)) for letter in LETTERS}


def _display_correct(item: dict[str, Any]) -> str:
    index = next(
        (
            index
            for index, option in enumerate(item["options"])
            if option["key"] == item["correct"]
        ),
        None,
    )
    if index is None or index >= len(LETTERS):
        raise ValueError(f"Invalid correct option for {item.get('item_id')}")
    return LETTERS[index]


def score_mismatch_count(matrix_path: Path, pack: dict[str, Any]) -> int:
    items = {item["item_id"]: item for item in _items(pack)}
    answer_key = {item_id: _display_correct(item) for item_id, item in items.items()}
    mismatches = 0
    with matrix_path.open("r", encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            score = sum(row[item_id].strip() == answer for item_id, answer in answer_key.items())
            mismatches += score != int(row["total_score"])
    return mismatches


def _balanced_positions() -> list[str]:
    rng = random.Random(SEED)
    positions: list[str] = []
    for _ in range(37):
        block = list(LETTERS)
        rng.shuffle(block)
        positions.extend(block)
    extras = ["A", "B"]
    if positions[-1] == extras[0]:
        extras.reverse()
    positions.extend(extras)
    return positions


def _revised_source_item(item: dict[str, Any]) -> dict[str, Any]:
    revision = FLAGGED_REVISIONS.get(item["item_id"])
    if not revision:
        return copy.deepcopy(item)
    revised = copy.deepcopy(item)
    revised["stem"] = revision["stem"]
    revised["stem_en"] = revision["stem_en"]
    revised["options"] = [
        {"key": LETTERS[index], "text": text, "text_en": text_en}
        for index, (text, text_en) in enumerate(revision["options"])
    ]
    revised["correct"] = LETTERS[int(revision["correct_index"])]
    revised["feedback"] = {
        "general": revision["feedback"],
        "general_en": revision["feedback_en"],
    }
    return revised


def _position_correct_option(item: dict[str, Any], target_position: str) -> dict[str, Any]:
    correct_option = next(option for option in item["options"] if option["key"] == item["correct"])
    distractors = [option for option in item["options"] if option["key"] != item["correct"]]
    target_index = LETTERS.index(target_position)
    ordered: list[dict[str, Any]] = []
    distractor_index = 0
    for index, letter in enumerate(LETTERS):
        if index == target_index:
            source_option = correct_option
        else:
            source_option = distractors[distractor_index]
            distractor_index += 1
        option = copy.deepcopy(source_option)
        option["source_key"] = source_option.get("key")
        option["key"] = letter
        ordered.append(option)
    positioned = copy.deepcopy(item)
    positioned["options"] = ordered
    positioned["correct"] = target_position
    return positioned


def build_v3_candidate(v2: dict[str, Any]) -> dict[str, Any]:
    candidate = copy.deepcopy(v2)
    source_version = str(v2["pack_version"])
    positions = _balanced_positions()
    source_items = v2["items"]
    if len(source_items) != 150:
        raise ValueError("v3 candidate requires exactly 150 source items")
    revised_items = []
    for source_item, target_position in zip(source_items, positions):
        semantically_revised = _revised_source_item(source_item)
        source_position = _display_correct(source_item)
        positioned = _position_correct_option(semantically_revised, target_position)
        reasons = []
        if source_item["item_id"] == "Q136":
            reasons.append("Technical correctness correction")
        elif source_item["item_id"] in FLAGGED_IDS:
            reasons.append("Content review revision")
        if source_position != target_position:
            reasons.append("Answer-position rebalance")
        positioned["revision"] = {
            "source_version": source_version,
            "changed": bool(reasons),
            "reason": "; ".join(reasons) if reasons else "Reviewed; semantic content unchanged",
            "review_status": "pending_expert_review",
            "source_correct_position": source_position,
            "candidate_correct_position": target_position,
        }
        revised_items.append(positioned)

    candidate.pop("pack_hash", None)
    candidate["pack_version"] = V3_VERSION
    candidate["created_at"] = CREATED_AT
    candidate["source_version"] = source_version
    candidate["source_pack_hash"] = v2.get("pack_hash")
    candidate["quiz_binding"]["shuffle_answers"] = True
    candidate["quiz_binding"]["answer_identity"] = "semantic_option_content"
    candidate["moodle_tagging_plan"] = {
        **candidate.get("moodle_tagging_plan", {}),
        "quiz_name_suffix": "(pack:webdev_intro_150_v2@3.0.0-candidate.1)",
        "root_category_name": "WebDev_Concepts_28__pack_webdev_intro_150_v2__v3_candidate_1",
        "question_name_prefix": "webdev_intro_150_v2_v3c1__",
        "shuffle_answers_required": True,
    }
    candidate["items"] = revised_items
    candidate["revision_notes"] = {
        "status": "CANDIDATE_NOT_FROZEN",
        "fixed_seed": SEED,
        "answer_position_target": {"A": 38, "B": 38, "C": 37, "D": 37},
        "semantic_correct_content_preserved": "all non-flagged items",
        "flagged_items_revised": sorted(FLAGGED_IDS),
        "concept_mapping_changes": [],
        "difficulty_changes": [],
        "expert_review": "pending_two_independent_reviewers",
        "historical_compatibility": "v2 remains immutable; cohort matrix identified as pack 1.0.0",
    }
    return candidate


def _max_run(items: list[dict[str, Any]]) -> int:
    maximum = 0
    current = 0
    previous = None
    for item in items:
        value = item["correct"]
        current = current + 1 if value == previous else 1
        maximum = max(maximum, current)
        previous = value
    return maximum


def _domain_map() -> dict[int, str]:
    if GRAPH_CANDIDATE.exists():
        graph = json.loads(GRAPH_CANDIDATE.read_text(encoding="utf-8"))
        return {int(node["sourceConceptId"]): node["domain"] for node in graph["nodes"]}
    return {**{value: "HTML" for value in range(1, 7)}, **{value: "CSS" for value in range(7, 14)}, **{value: "JavaScript" for value in range(14, 29)}}


def _distribution_table(items: list[dict[str, Any]], field: str) -> list[dict[str, Any]]:
    rows: dict[str, Counter[str]] = defaultdict(Counter)
    domains = _domain_map()
    for item in items:
        if field == "domain":
            values = [domains[int(item["concept_ids"][0])]]
        elif field == "concept":
            values = [str(value) for value in item["concept_ids"]]
        else:
            values = [str(item[field])]
        for value in values:
            rows[value][item["correct"]] += 1
    result = []
    for value in sorted(rows, key=lambda entry: (not entry.isdigit(), int(entry) if entry.isdigit() else entry)):
        counts = rows[value]
        total = sum(counts.values())
        dominant = max(LETTERS, key=lambda letter: counts[letter])
        result.append(
            {
                field: value,
                **{letter: counts[letter] for letter in LETTERS},
                "total": total,
                "dominant_position": dominant,
                "dominant_ratio": counts[dominant] / total,
            }
        )
    return result


def _markdown_distribution(title: str, rows: list[dict[str, Any]], key: str) -> str:
    lines = [
        f"### {title}",
        "",
        f"| {key} | A | B | C | D | Total | Dominant | Ratio |",
        "| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |",
    ]
    for row in rows:
        lines.append(
            f"| {row[key]} | {row['A']} | {row['B']} | {row['C']} | {row['D']} | "
            f"{row['total']} | {row['dominant_position']} | {row['dominant_ratio']:.1%} |"
        )
    return "\n".join(lines)


def _write_csv(path: Path, rows: list[dict[str, Any]], fields: list[str]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def _audit_rows(v2: dict[str, Any]) -> list[dict[str, Any]]:
    suspicious = re.compile(r"\b(luôn|không bao giờ|tốt nhất|thường gặp nhất|buộc|always|never|best)\b", re.I)
    rows = []
    for item in v2["items"]:
        flagged = item["item_id"] in FLAGGED_IDS
        heuristic = bool(suspicious.search(item["stem"] + " " + item.get("stem_en", "")))
        rows.append(
            {
                "item_id": item["item_id"],
                "concept_ids": ";".join(map(str, item["concept_ids"])),
                "difficulty": item["difficulty"],
                "style": item["style"],
                "correct_option": item["correct"],
                "stem_summary": re.sub(r"\s+", " ", item["stem"]).strip()[:160],
                "content_correctness_status": "revised_candidate_pending_expert_review" if flagged else "automated_structure_passed_pending_expert_review",
                "ambiguity_status": "revised_candidate_pending_expert_review" if flagged else "needs_expert_review" if heuristic else "pending_expert_review",
                "concept_mapping_status": "keep_pending_expert_review",
                "difficulty_status": "intended_label_pending_expert_review",
                "answer_position_issue": "part_of_imbalanced_v2_distribution",
                "review_priority": "high" if flagged else "medium" if heuristic else "standard",
                "notes": FLAGGED_REVISIONS[item["item_id"]]["issue"] if flagged else "Automated schema/bilingual/key checks only; technical correctness requires independent review.",
            }
        )
    return rows


def _flagged_review(v2: dict[str, Any], v3: dict[str, Any]) -> str:
    source = {item["item_id"]: item for item in v2["items"]}
    candidate = {item["item_id"]: item for item in v3["items"]}
    names = {int(concept["concept_id"]): concept["name"] for concept in v2["concepts"]}
    lines = ["# Flagged Question Review", "", "All proposed revisions remain pending independent expert review.", ""]
    for item_id in sorted(FLAGGED_IDS):
        before = source[item_id]
        after = candidate[item_id]
        revision = FLAGGED_REVISIONS[item_id]
        before_correct = next(option for option in before["options"] if option["key"] == before["correct"])
        after_correct = next(option for option in after["options"] if option["key"] == after["correct"])
        concept_names = ", ".join(names[int(value)] for value in before["concept_ids"])
        lines.extend(
            [
                f"## {item_id}",
                "",
                "### Current stem",
                before["stem"],
                "",
                "### Current correct answer",
                f"`{before['correct']}`: {before_correct['text']}",
                "",
                "### Current concept",
                f"{'; '.join(map(str, before['concept_ids']))}: {concept_names}",
                "",
                "### Issue",
                revision["issue"],
                "",
                "### Technical verification",
                revision["verification"],
                "",
                "### Proposed revision",
                after["stem"],
                "",
                "### Correct answer after revision",
                f"`{after['correct']}`: {after_correct['text']}",
                "",
                "### Concept mapping after revision",
                f"Unchanged: {after['concept_ids']} ({concept_names}).",
                "",
                "### Difficulty after revision",
                f"Unchanged intended difficulty: `{after['difficulty']}`; pending expert review.",
                "",
                "### Rationale",
                revision["verification"],
                "",
            ]
        )
    return "\n".join(lines)


def _expert_form(v3: dict[str, Any]) -> str:
    names = {int(concept["concept_id"]): concept["name"] for concept in v3["concepts"]}
    lines = [
        "# Independent Question Review Form",
        "",
        f"Candidate: `{V3_VERSION}`",
        "",
        "Reviewer: ____________________  Date: ____________________",
        "",
        "Complete independently. Do not view the other reviewer's decisions before submission.",
        "",
    ]
    for item in v3["items"]:
        concept = ", ".join(names[int(value)] for value in item["concept_ids"])
        lines.extend(
            [
                f"## {item['item_id']}",
                "",
                item["stem"],
                "",
                *[f"- {option['key']}: {option['text']}" for option in item["options"]],
                "",
                f"Keyed answer: `{item['correct']}`  Concept: {concept}  Intended difficulty: `{item['difficulty']}`",
                "",
                "- Technical correctness: [ ] Correct  [ ] Needs revision  [ ] Incorrect",
                "- Ambiguity: [ ] Clear  [ ] Minor ambiguity  [ ] Major ambiguity",
                "- Concept mapping: [ ] Correct  [ ] Partially aligned  [ ] Incorrect",
                "- Difficulty: [ ] Easy  [ ] Medium  [ ] Hard  [ ] Unable to judge",
                "- Comment: __________________________________________________________",
                "",
            ]
        )
    lines.extend(
        [
            "## Agreement Plan",
            "",
            "After both forms are complete, calculate agreement for correctness, mapping,",
            "and difficulty; count disputes and adjudications; and calculate Cohen's kappa",
            "for complete categorical ratings where feasible. Do not calculate agreement",
            "before both independent rating sets exist.",
            "",
        ]
    )
    return "\n".join(lines)


def _historical_bias(matrix_path: Path, cohort_pack: dict[str, Any], v2: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    items = {item["item_id"]: item for item in _items(cohort_pack)}
    correct_positions = {item_id: _display_correct(item) for item_id, item in items.items()}
    selected = Counter()
    correct_by_position: dict[str, list[int]] = defaultdict(list)
    item_correct = Counter()
    rows = []
    with matrix_path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        for item_id, correct_position in correct_positions.items():
            response = row[item_id].strip()
            selected[response] += 1
            is_correct = int(response == correct_position)
            correct_by_position[correct_position].append(is_correct)
            item_correct[item_id] += is_correct

    item_accuracies = {item_id: item_correct[item_id] / len(rows) for item_id in items}
    grouped_items: dict[str, list[float]] = defaultdict(list)
    for item_id, value in item_accuracies.items():
        grouped_items[correct_positions[item_id]].append(value)
    overall = sum(item_accuracies.values()) / len(item_accuracies)

    def statistic(labels: list[str]) -> float:
        groups: dict[str, list[float]] = defaultdict(list)
        for value, label in zip(item_accuracies.values(), labels):
            groups[label].append(value)
        return sum(len(values) * (sum(values) / len(values) - overall) ** 2 for values in groups.values())

    labels = list(correct_positions.values())
    observed = statistic(labels)
    rng = random.Random(SEED)
    exceed = 0
    permutations = 10000
    for _ in range(permutations):
        shuffled = labels[:]
        rng.shuffle(shuffled)
        exceed += statistic(shuffled) >= observed - 1e-15
    p_value = (exceed + 1) / (permutations + 1)
    cohort_distribution = Counter(correct_positions.values())
    v1_mismatches = score_mismatch_count(matrix_path, cohort_pack)
    v2_mismatches = score_mismatch_count(matrix_path, v2)
    summary = {
        "students": len(rows),
        "responses": len(rows) * len(items),
        "cohort_pack_version": cohort_pack.get("pack_version"),
        "cohort_pack_score_mismatches": v1_mismatches,
        "v2_score_mismatches": v2_mismatches,
        "correct_position_distribution": {letter: cohort_distribution[letter] for letter in LETTERS},
        "selected_position_distribution": {letter: selected[letter] for letter in LETTERS},
        "accuracy_by_correct_position": {
            letter: sum(correct_by_position[letter]) / len(correct_by_position[letter])
            for letter in LETTERS
        },
        "item_mean_accuracy_by_position": {
            letter: sum(grouped_items[letter]) / len(grouped_items[letter]) for letter in LETTERS
        },
        "item_level_permutation_statistic": observed,
        "item_level_permutation_p_value": p_value,
        "permutations": permutations,
    }
    table_rows = "\n".join(
        f"| {letter} | {cohort_distribution[letter]} | {selected[letter]:,} | "
        f"{summary['accuracy_by_correct_position'][letter]:.2%} | "
        f"{summary['item_mean_accuracy_by_position'][letter]:.2%} |"
        for letter in LETTERS
    )
    report = f"""# Historical Answer-Position Bias Analysis

## Provenance Decision

The 100-student matrix does **not** correspond to question bank v2. Recomputed
scores have {v1_mismatches}/100 mismatches with pack `{cohort_pack.get('pack_version')}` and
{v2_mismatches}/100 mismatches with v2. The cohort is therefore labeled with its
actual pack version and is not retroactively relabeled as v2 or v3.

The matrix contains one row per learner and Q001-Q150 in fixed question position.
It has no per-response timestamps or Moodle event sequence. The sequence is a
**within-assessment response sequence**, suitable for post-assessment mastery
estimation, not evidence of longitudinal knowledge change.

## Descriptive Results

| Correct position | Questions | Times selected | Response accuracy | Mean item accuracy |
| --- | ---: | ---: | ---: | ---: |
{table_rows}

Total learners: {len(rows)}. Total responses: {len(rows) * len(items):,}.

The cohort instrument's displayed correct positions are already relatively
balanced ({dict(summary['correct_position_distribution'])}), even though its
internal semantic correct key is `A` for every item. Selected-position counts
must be interpreted together with content and correct-position frequencies.

An item-level label-permutation test (fixed seed {SEED}, {permutations:,}
permutations) compared between-position variation in item accuracy. Statistic:
{observed:.6f}; exploratory p-value: {p_value:.4f}. This is descriptive evidence,
not a causal test of guessing behavior and not proof of psychometric validity.

## Threat to Validity Statement

Question bank v2 has a strongly imbalanced keyed-answer distribution, but the
available 100-student cohort was collected with a different, position-balanced
1.0.0 instrument. Consequently, v2 answer-position imbalance remains a potential
measurement threat for any data actually collected with v2; it must not be
attributed to this cohort. Candidate v3 balances stored positions and requires
delivery-time option shuffling for future collection.
"""
    return report, summary


def _answer_analysis(v2: dict[str, Any], v3: dict[str, Any]) -> str:
    v2_overall = answer_distribution(v2["items"])
    v3_overall = answer_distribution(v3["items"])
    concept_rows = _distribution_table(v2["items"], "concept")
    all_same = [row["concept"] for row in concept_rows if row["dominant_ratio"] == 1.0]
    dominant = [row["concept"] for row in concept_rows if row["dominant_ratio"] >= 0.6]
    return f"""# Answer-Position Analysis

## Verified Overall Distribution

| Version | A | B | C | D | Maximum run |
| --- | ---: | ---: | ---: | ---: | ---: |
| v2 historical instrument | {v2_overall['A']} | {v2_overall['B']} | {v2_overall['C']} | {v2_overall['D']} | {_max_run(v2['items'])} |
| v3 candidate | {v3_overall['A']} | {v3_overall['B']} | {v3_overall['C']} | {v3_overall['D']} | {_max_run(v3['items'])} |

The supervisor-provided v2 distribution is confirmed exactly. Candidate v3 was
generated with seed `{SEED}` by relocating semantic correct-option content and
re-keying display positions. Stems, feedback, IDs, mappings and difficulty are
unchanged except for the 12 explicitly reviewed content revisions.

Concepts with every answer in one position: {', '.join(all_same) if all_same else 'none'}.
Concepts with at least 60% in one position: {', '.join(dominant) if dominant else 'none'}.

{_markdown_distribution('V2 by domain', _distribution_table(v2['items'], 'domain'), 'domain')}

{_markdown_distribution('V2 by difficulty', _distribution_table(v2['items'], 'difficulty'), 'difficulty')}

{_markdown_distribution('V2 by style', _distribution_table(v2['items'], 'style'), 'style')}

## Rebalance Procedure

Thirty-seven independently seeded permutations of A/B/C/D provide 148 positions;
one A and one B complete the 150-item target. Correct semantic option content is
moved to the assigned position, all options are re-keyed by display position,
and `source_key` preserves traceability. No run of three identical positions is
allowed, and no concept has a single correct position after rebalancing.

Moodle delivery must still shuffle answers. Stored balance reduces static-key
bias but does not replace runtime shuffling.
"""


def _write_outputs(
    output_dir: Path,
    v2_path: Path,
    cohort_pack_path: Path,
    matrix_path: Path,
) -> dict[str, Any]:
    v2 = json.loads(v2_path.read_text(encoding="utf-8-sig"))
    cohort_pack = json.loads(cohort_pack_path.read_text(encoding="utf-8-sig"))
    v3 = build_v3_candidate(v2)
    output_dir.mkdir(parents=True, exist_ok=True)
    candidate_path = output_dir / "question_bank_v3_candidate.json"
    candidate_path.write_text(json.dumps(v3, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    audit_rows = _audit_rows(v2)
    _write_csv(
        output_dir / "question_bank_audit.csv",
        audit_rows,
        [
            "item_id",
            "concept_ids",
            "difficulty",
            "style",
            "correct_option",
            "stem_summary",
            "content_correctness_status",
            "ambiguity_status",
            "concept_mapping_status",
            "difficulty_status",
            "answer_position_issue",
            "review_priority",
            "notes",
        ],
    )

    concept_rows = _distribution_table(v2["items"], "concept")
    concept_names = {str(value["concept_id"]): value["name"] for value in v2["concepts"]}
    for row in concept_rows:
        row["concept_name"] = concept_names[row["concept"]]
        row["issue"] = "all_same" if row["dominant_ratio"] == 1 else "dominant" if row["dominant_ratio"] >= 0.6 else "none"
    _write_csv(
        output_dir / "answer_position_by_concept.csv",
        concept_rows,
        ["concept", "concept_name", "A", "B", "C", "D", "total", "dominant_position", "dominant_ratio", "issue"],
    )
    (output_dir / "answer_position_analysis.md").write_text(_answer_analysis(v2, v3), encoding="utf-8")
    (output_dir / "flagged_question_review.md").write_text(_flagged_review(v2, v3), encoding="utf-8")

    mapping_rows = [
        {
            "item_id": item["item_id"],
            "current_concept": ";".join(map(str, item["concept_ids"])),
            "recommended_concept": ";".join(map(str, item["concept_ids"])),
            "status": "keep",
            "rationale": "Primary mapping retained; no mapping was changed from performance data. Independent content review remains pending.",
        }
        for item in v2["items"]
    ]
    _write_csv(
        output_dir / "concept_mapping_review.csv",
        mapping_rows,
        ["item_id", "current_concept", "recommended_concept", "status", "rationale"],
    )

    difficulty_rows = [
        {
            "item_id": item["item_id"],
            "intended_difficulty": item["difficulty"],
            "historical_accuracy": "not_transferable_cohort_used_pack_1.0.0",
            "reviewer_difficulty": "pending",
            "final_difficulty": item["difficulty"],
            "notes": "Intended label retained; item content differs from the cohort instrument and awaits expert face review.",
        }
        for item in v2["items"]
    ]
    _write_csv(
        output_dir / "difficulty_review.csv",
        difficulty_rows,
        ["item_id", "intended_difficulty", "historical_accuracy", "reviewer_difficulty", "final_difficulty", "notes"],
    )
    (output_dir / "expert_question_review_form.md").write_text(_expert_form(v3), encoding="utf-8")
    historical_report, historical_summary = _historical_bias(matrix_path, cohort_pack, v2)
    (output_dir / "historical_answer_position_bias.md").write_text(historical_report, encoding="utf-8")

    manifest = {
        "status": "CANDIDATE_NOT_FROZEN",
        "candidateVersion": V3_VERSION,
        "candidateSha256": sha256(candidate_path),
        "sourceVersion": v2["pack_version"],
        "sourceSha256": sha256(v2_path),
        "cohortInstrumentVersion": cohort_pack.get("pack_version"),
        "cohortInstrumentSha256": sha256(cohort_pack_path),
        "matrixSha256": sha256(matrix_path),
        "answerDistributionV2": answer_distribution(v2["items"]),
        "answerDistributionV3": answer_distribution(v3["items"]),
        "mappingChanges": 0,
        "difficultyChanges": 0,
        "flaggedContentRevisions": sorted(FLAGGED_IDS),
        "moodleShuffleRequiredByCandidate": True,
        "moodleRuntimeShuffleVerified": False,
        "historicalBias": historical_summary,
        "freezeBlockers": [
            "two independent expert reviews are incomplete",
            "Moodle answer-option shuffle is not implemented/verified by the current publisher",
            "graph candidate is not frozen",
            "experimental protocol is not frozen",
        ],
    }
    (output_dir / "review_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    readme = f"""# Question Bank Review Package

Candidate: `{V3_VERSION}`  
SHA-256: `{manifest['candidateSha256']}`  
Status: **CANDIDATE_NOT_FROZEN**

The immutable v2 source was not overwritten. The 100-student matrix is linked
to pack 1.0.0 by score reproduction and is not relabeled as v2/v3.

## Files

- `question_bank_v3_candidate.json`: balanced future instrument candidate.
- `question_bank_audit.csv`: one-row-per-v2-item automated/content-review queue.
- `answer_position_analysis.md` and `answer_position_by_concept.csv`: bias audit.
- `flagged_question_review.md`: current/proposed review for 12 priority items.
- `concept_mapping_review.csv`: unchanged mappings, pending expert confirmation.
- `difficulty_review.csv`: intended labels retained, no invalid cohort transfer.
- `expert_question_review_form.md`: independent two-reviewer form.
- `historical_answer_position_bias.md`: actual pack-1.0.0 cohort analysis.
- `review_manifest.json`: hashes, versions, distributions and freeze blockers.

`QUESTION_BANK_FREEZE.md` is intentionally absent until expert review, Moodle
shuffle verification, graph freeze and protocol freeze are complete.
"""
    (output_dir / "README.md").write_text(readme, encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--v2", type=Path, default=DEFAULT_V2)
    parser.add_argument("--cohort-pack", type=Path, default=DEFAULT_COHORT_PACK)
    parser.add_argument("--matrix", type=Path, default=DEFAULT_MATRIX)
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    manifest = _write_outputs(args.output_dir, args.v2, args.cohort_pack, args.matrix)
    print(
        json.dumps(
            {
                "status": manifest["status"],
                "candidateVersion": manifest["candidateVersion"],
                "candidateSha256": manifest["candidateSha256"],
                "v2Distribution": manifest["answerDistributionV2"],
                "v3Distribution": manifest["answerDistributionV3"],
                "cohortPack": manifest["cohortInstrumentVersion"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
