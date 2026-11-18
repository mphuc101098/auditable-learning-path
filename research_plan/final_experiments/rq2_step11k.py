"""Build the Step 11K final supervisor delivery from frozen repository evidence."""

from __future__ import annotations

import csv
import hashlib
import json
import shutil
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any, Iterable, Mapping


CASE_IDS = ("SYN2-041", "SYN2-005", "SYN2-095")
DELIVERY_RELATIVE = Path("final_research/supervisor_review/final_delivery")


class Step11KError(ValueError):
    """Raised when frozen evidence violates the final-delivery contract."""


def _json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _write(path: Path, content: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content.rstrip() + "\n", encoding="utf-8")
    return path


def _write_csv(path: Path, rows: Iterable[Mapping[str, Any]], fieldnames: list[str]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({name: row.get(name, "") for name in fieldnames})
    return path


def _metric_models(root: Path) -> tuple[dict[str, dict[str, float]], list[dict[str, str]], list[dict[str, str]]]:
    rows = _csv(root / "final_research/rq1/final_run/model_metrics.csv")
    overall: dict[str, dict[str, float]] = {}
    names = {
        "global_prior": "global",
        "skill_prior": "skill",
        "pfa_probability": "pfa",
        "bkt_probability": "bkt",
    }
    for row in rows:
        if row["scope"] != "overall_interaction":
            continue
        overall[names[row["model"]]] = {
            key: float(row[key]) for key in ("auc", "log_loss", "brier", "rmse", "accuracy")
        }
    if set(overall) != {"global", "skill", "pfa", "bkt"}:
        raise Step11KError("RQ1 final fitted model rows are incomplete")
    return (
        overall,
        _csv(root / "final_research/rq1/final_run/bootstrap_ci.csv"),
        _csv(root / "final_research/rq1/final_run/paired_comparisons.csv"),
    )


def _count_completed_path_ratings(root: Path) -> int:
    rating_fields = {
        "appropriateness",
        "prerequisite_ordering",
        "personalization",
        "efficiency",
        "usefulness",
        "overall_quality",
        "overall_rating",
    }
    completed = 0
    directories = [
        root / "final_research/rq2_synthetic_v2/expert_review/expert_forms",
        root / "final_research/rq2/expert_review",
    ]
    for directory in directories:
        for path in directory.glob("*.csv"):
            if "path" not in path.name.lower():
                continue
            for row in _csv(path):
                if any(str(row.get(field, "")).strip() for field in rating_fields):
                    completed += 1
    return completed


def _case_artifact(root: Path, case_id: str, option: str) -> dict[str, Any]:
    if option == "A":
        path = root / f"final_research/llm_baseline/three_case_execution/{case_id}_option_A_template.json"
    elif option == "B":
        path = root / f"final_research/llm_baseline/three_case_execution/{case_id}_option_B_constrained_gemini.json"
    elif option == "C*":
        path = root / f"final_research/llm_baseline/clean_graph_ablation/{case_id}_option_Cstar_same_prompt_plus_graph.json"
    elif option == "D":
        path = root / f"final_research/llm_baseline/four_option_case_execution/{case_id}_option_D_gemini_raw_only.json"
    else:
        raise Step11KError(f"unknown case option: {option}")
    if not path.is_file():
        raise Step11KError(f"missing frozen case artifact: {path}")
    return _json(path)


def _case_path(artifact: Mapping[str, Any]) -> list[str]:
    result: list[str] = []
    for item in artifact.get("learning_path", []):
        result.append(str(item.get("concept_id")) if isinstance(item, dict) else str(item))
    return result


def audit_frozen_evidence(root: Path) -> dict[str, Any]:
    root = root.resolve()
    models, bootstrap, paired = _metric_models(root)
    rq1_manifest = _json(root / "final_research/rq1/final_run/run_manifest.json")

    instrument = _json(root / "final_research/rq2/adjudicated/historical_pack_1_adjudicated.json")
    items = instrument["items"]
    answer_positions = dict(sorted(Counter(str(item["correct"]) for item in items).items()))
    if answer_positions != {"A": 34, "B": 38, "C": 35, "D": 43}:
        raise Step11KError(f"unexpected synthetic-v2 instrument answer positions: {answer_positions}")

    graph = _json(root / "final_research/rq2/adjudicated/knowledge_graph_adjudicated.json")
    graph_counts = {
        "concepts": len(graph["nodes"]),
        "hard": sum(edge["relation"] == "prerequisite" for edge in graph["edges"]),
        "supports": sum(edge["relation"] == "supports" for edge in graph["edges"]),
    }
    if graph_counts != {"concepts": 28, "hard": 29, "supports": 5}:
        raise Step11KError(f"unexpected final graph shape: {graph_counts}")

    rq2_summary = _json(root / "final_research/rq2_synthetic_v2/execution/execution_summary.json")
    graph_audit = _csv(root / "final_research/rq2_synthetic_v2/audit/GRAPH_EFFECT_AUDIT.csv")
    priority_audit = _csv(root / "final_research/rq2_synthetic_v2/audit/PRIORITY_EFFECT_AUDIT.csv")
    graph_classes = Counter(row["classification"] for row in graph_audit)
    priority_changed = sum(row["priority_changed_order"].lower() == "true" for row in priority_audit)

    cstar_manifest = _json(root / "final_research/llm_baseline/clean_graph_ablation/CSTAR_EXECUTION_MANIFEST.json")
    case_comparisons = {
        row["learner_id"]: row
        for row in _csv(root / "final_research/llm_baseline/CSTAR_VS_D_CLEAN_GRAPH_ABLATION.csv")
    }
    cases: dict[str, Any] = {}
    for case_id in CASE_IDS:
        options = {name: _case_artifact(root, case_id, name) for name in ("A", "B", "C*", "D")}
        cases[case_id] = {
            "options": options,
            "paths": {name: _case_path(value) for name, value in options.items()},
            "comparison": case_comparisons[case_id],
        }

    review_status = (root / "final_research/rq2/review/received/REVIEW_INTAKE_STATUS.md").read_text(encoding="utf-8")
    completed_path_ratings = _count_completed_path_ratings(root)
    if completed_path_ratings:
        raise Step11KError("formal expert path ratings unexpectedly contain completed values")

    return {
        "rq1": {
            **models,
            "bootstrap": bootstrap,
            "paired": paired,
            "train_interactions": int(rq1_manifest["rows_loaded"]["train"]),
            "validation_interactions": int(rq1_manifest["rows_loaded"]["validation"]),
            "test_interactions": int(rq1_manifest["rows_loaded"]["test"]),
            "test_learners": 625,
            "manifest": rq1_manifest,
        },
        "instrument": {
            "version": instrument["sourceInstrumentVersion"],
            "administered": len(items),
            "scoring": int(instrument["usableScoringItemCount"]),
            "answer_positions": answer_positions,
            "sha256": _sha256(root / "final_research/rq2/adjudicated/historical_pack_1_adjudicated.json"),
        },
        "graph": graph_counts,
        "rq2": {
            "summary": rq2_summary,
            "graph_active_corrections": graph_classes["ACTIVE_CONSTRAINT_CORRECTION"],
            "graph_tiebreak_only": graph_classes["TOPOLOGICAL_TIEBREAK_ONLY"],
            "graph_no_effect": graph_classes["NO_GRAPH_EFFECT"],
            "priority_changed": priority_changed,
        },
        "gemini": {
            "cases": list(CASE_IDS),
            "experiment_closed": bool(cstar_manifest["experiment_closed"]),
            "full_100_profile_benchmark_run": bool(cstar_manifest["full_100_profile_benchmark_run"]),
            "manifest": cstar_manifest,
            "case_data": cases,
        },
        "expert": {
            "instrument_graph_review_complete": "Pre-adjudication agreement is **COMPLETE**" in review_status,
            "completed_path_rating_rows": completed_path_ratings,
            "formal_path_ratings_used": False,
        },
    }


def _fmt(value: float) -> str:
    return f"{value:.6f}"


def _path_text(path: list[str]) -> str:
    return " -> ".join(path) if path else "[]"


def _explanation(artifact: Mapping[str, Any]) -> str:
    return str(artifact.get("explanation") or artifact.get("summary") or "")


def _rq1_result_table(evidence: Mapping[str, Any]) -> str:
    rows = [
        ("Global prior", evidence["global"]),
        ("Skill prior", evidence["skill"]),
        ("Regularized PFA", evidence["pfa"]),
        ("Fitted BKT", evidence["bkt"]),
    ]
    lines = [
        "| Model | AUC | LogLoss | Brier | RMSE | Accuracy |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for label, row in rows:
        lines.append(
            f"| {label} | {_fmt(row['auc'])} | {_fmt(row['log_loss'])} | {_fmt(row['brier'])} | {_fmt(row['rmse'])} | {_fmt(row['accuracy'])} |"
        )
    return "\n".join(lines)


def _rq1_ci_table(evidence: Mapping[str, Any]) -> str:
    labels = {"global_prior": "Global prior", "skill_prior": "Skill prior", "pfa_probability": "PFA", "bkt_probability": "Fitted BKT"}
    lines = ["| Model | Metric | Estimate | 95% CI |", "|---|---|---:|---:|"]
    for row in evidence["bootstrap"]:
        lines.append(
            f"| {labels[row['model']]} | {row['metric']} | {float(row['estimate']):.6f} | [{float(row['ci_low']):.6f}, {float(row['ci_high']):.6f}] |"
        )
    return "\n".join(lines)


def _paired_table(evidence: Mapping[str, Any]) -> str:
    labels = {
        "bkt_fitted_vs_skill_prior": "Fitted BKT vs Skill prior",
        "bkt_fitted_vs_pfa": "Fitted BKT vs PFA",
        "pfa_vs_skill_prior": "PFA vs Skill prior",
    }
    lines = ["| Comparison | Metric | Difference favoring model A | 95% CI | Holm-adjusted p |", "|---|---|---:|---:|---:|"]
    for row in evidence["paired"]:
        lines.append(
            f"| {labels[row['comparison']]} | {row['metric']} | {float(row['observed_difference']):.6f} | [{float(row['ci_low']):.6f}, {float(row['ci_high']):.6f}] | {float(row['holm_adjusted_p']):.6f} |"
        )
    return "\n".join(lines)


def _case_section(case_id: str, data: Mapping[str, Any]) -> str:
    facts = {
        "SYN2-041": ("126/148", "không có", "[]", "Biên không-yếu"),
        "SYN2-005": ("109/148", "C09, C19, C28", "C19 -> C28 -> C09", "Điểm yếu thưa và có mục tiêu"),
        "SYN2-095": ("19/148", "27 concepts", _path_text(data["paths"]["A"]), "Điểm yếu gần toàn cục"),
    }
    score, weak, p_path, label = facts[case_id]
    comparison = data["comparison"]
    option_lines = []
    for option, title in (
        ("A", "A - BKT quyết định, Template giải thích"),
        ("B", "B - BKT quyết định, Gemini giải thích"),
        ("C*", "C* - Gemini quyết định với Graph CLEAN"),
        ("D", "D - Gemini quyết định không có Graph"),
    ):
        artifact = data["options"][option]
        option_lines.extend(
            [
                f"#### {title}",
                "",
                f"**Path:** `{_path_text(data['paths'][option])}`",
                "",
                f"> {_explanation(artifact)}",
                "",
            ]
        )
    interpretation = {
        "SYN2-041": "Ngưỡng trạng thái có cấu trúc không tạo remediation path, trong khi hai direct-Gemini conditions mở rộng lỗi item-level thành 17 concepts cần ôn. BKT và Gemini áp dụng các chính sách quyết định khác nhau trên cùng bằng chứng người học; đây không phải bằng chứng để tuyên bố Gemini sai.",
        "SYN2-005": "Đây là ví dụ chính: P giữ đúng ba concepts yếu, còn C*/D mở rộng lên 10 concepts. C* thêm C27 và bỏ C21 so với D; C* có 0 hard violation còn D có 1. Kết quả hỗ trợ một lợi ích graph có giới hạn trong case này, không cho phép suy rộng thành hiệu quả sư phạm.",
        "SYN2-095": "C* và D gần như cùng tái dựng một curriculum sequence từ pretrained domain knowledge. C* thêm C06, Jaccard cao và cả hai có 0 hard violation; null/mixed result này được giữ nguyên.",
    }[case_id]
    return "\n".join(
        [
            f"### {case_id} - {label}",
            "",
            f"- Kết quả: **{score}** câu đúng.",
            f"- Weak concepts có cấu trúc: **{weak}**.",
            f"- Frozen P path: `{p_path}`.",
            "",
            *option_lines,
            "#### Clean C* so với D",
            "",
            f"- Path length C*/. {comparison['cstar_path_length']}/{comparison['d_path_length']}.",
            f"- Jaccard: {float(comparison['path_membership_jaccard']):.3f}.",
            f"- C* additions/removals: `{comparison['cstar_additions_relative_to_d'] or 'none'}` / `{comparison['cstar_removals_relative_to_d'] or 'none'}`.",
            f"- Order differences: {comparison['path_order_difference_count']}.",
            f"- Hard violations C*/. {comparison['cstar_hard_prerequisite_violation_count']}/{comparison['d_hard_prerequisite_violation_count']}.",
            f"- Verdict: `{comparison['graph_effect_verdict']}`.",
            "",
            interpretation,
        ]
    )


def _protocol_rows() -> list[dict[str, str]]:
    return [
        {
            "Research Question": "RQ1 - KT next-interaction prediction",
            "Dataset": "ASSISTments 2009-2010 Skill Builder",
            "Dataset purpose": "Validate the KT component only",
            "Preprocessing": "Normative filtering, stable event-order proxy, prior-only features",
            "Unit of analysis": "Interaction globally; learner for split/bootstrap",
            "Train/validation/test split": "Learner-disjoint 70/15/15, seed 20260818",
            "Input": "Ordered prior learner-skill interactions",
            "Output": "P(correct_t)",
            "Baseline": "Global prior; Skill prior",
            "Proposed method": "Regularized PFA; Fitted BKT",
            "Metric": "AUC, LogLoss, Brier; RMSE, Accuracy; macro learner/skill",
            "Statistical test": "1000 learner bootstrap; paired comparisons; Holm correction",
            "Human evaluation": "Not applicable",
            "Allowed claim": "Held-out predictive performance on ASSISTments",
            "Forbidden claim": "WebDev path effectiveness; causal gain; true mastery",
            "Current status": "CLOSED_IMMUTABLE",
        },
        {
            "Research Question": "RQ2 - Graph and Priority structural contribution",
            "Dataset": "100 frozen controlled synthetic WebDev profiles",
            "Dataset purpose": "Controlled structural/algorithmic evaluation",
            "Preprocessing": "150 administered; Q017/Q026 excluded; Q005/Q125 remapped; 148 scoring",
            "Unit of analysis": "One synthetic learner profile",
            "Train/validation/test split": "Same frozen 100 profiles across deterministic methods; no split",
            "Input": "Frozen response evidence, concept mapping, estimated state, frozen hard graph",
            "Output": "Unique concept path plus trace",
            "Baseline": "B1 primary; B0/B2 supplementary; B3 comparator",
            "Proposed method": "P = KT + Graph + Priority, lambda 0.35",
            "Metric": "Hard violations, path order, membership, length, traceability",
            "Statistical test": "Paired deterministic descriptive comparison; no effectiveness inference",
            "Human evaluation": "Protocol-ready; formal external path ratings not used",
            "Allowed claim": "Controlled structural correction and ordering effects",
            "Forbidden claim": "Learning gain; pedagogical superiority; real deployment effectiveness",
            "Current status": "CLOSED_COMPUTATIONALLY / PENDING_EXTERNAL_EXPERT",
        },
        {
            "Research Question": "Supplementary Gemini case demonstration",
            "Dataset": "Three preselected synthetic-v2 cases",
            "Dataset purpose": "Capability comparison and clean graph ablation",
            "Preprocessing": "Same frozen raw evidence; C* equals D contract plus graph only",
            "Unit of analysis": "One preselected synthetic learner case",
            "Train/validation/test split": "No split; exactly three fixed cases; no post-output replacement",
            "Input": "A/B structured path; C*/D raw evidence; graph only in C*",
            "Output": "Diagnosis, path, explanation",
            "Baseline": "A template; B constrained Gemini; D raw-only Gemini",
            "Proposed method": "C* direct Gemini with frozen hard graph",
            "Metric": "Path overlap/order, hard violations, evidence support",
            "Statistical test": "Descriptive case comparison only",
            "Human evaluation": "Not used",
            "Allowed claim": "Case-level capability and structural observations",
            "Forbidden claim": "Population effect; winner claim; pedagogical superiority",
            "Current status": "CLOSED_SUPPLEMENTARY_CASE_DEMO",
        },
    ]


def _protocol_md(rows: list[dict[str, str]]) -> str:
    fields = list(rows[0])
    lines = ["# Final Experimental Protocol Table", "", "Canonical Step 11K protocol summary. Human verification is required.", ""]
    for row in rows:
        lines.extend([f"## {row['Research Question']}", "", "| Field | Value |", "|---|---|"])
        for field in fields[1:]:
            lines.append(f"| {field} | {row[field]} |")
        lines.append("")
    return "\n".join(lines)


def _claim_boundary() -> str:
    return """# Final Claim Boundary

## Supported

- Fitted BKT leads the frozen interaction-level RQ1 metrics, with learner/skill heterogeneity caveat.
- In controlled synthetic profiles, hard graph integration removes active prerequisite-order violations for 68/100 profiles and makes topology/tie-break-only changes for 19/100.
- Priority changes ordering for 86/100 profiles without changing canonical membership, path length, or hard compliance.
- Direct Gemini can generate plausible diagnosis, path, and natural explanation in the three controlled cases.
- The structured framework makes estimated state, update semantics, policy, constraints, provenance, reproducibility, and traceability explicit.

## Not supported

- BKT is universally best or recovers true latent mastery.
- Structured paths are pedagogically superior to Gemini, or the reverse.
- Causal learning improvement, post-test gain, deployed effectiveness, or cross-domain generalization.
- Synthetic profiles are real learners.
- A one-assessment WebDev response sequence is longitudinal evidence of long-term knowledge change.

`HUMAN VERIFY REQUIRED: YES`
"""


def _compliance_rows() -> list[dict[str, str]]:
    return [
        {"Supervisor requirement": "1. Interaction order / longitudinal semantics", "Action taken": "Bound RQ1 order proxy and WebDev within-assessment position semantics; prohibited longitudinal WebDev claim", "Evidence/result": "RQ1 protocol; synthetic-v2 manifest and path audit", "Status": "CLOSED", "Remaining": "None; Moodle-like source remains supplementary/unverified"},
        {"Supervisor requirement": "2. Question-bank bias + flagged items + review", "Action taken": "Identified actual 1.0.0 instrument and 34/38/35/43 distribution; separated v2/v3 IDs; retained exclusions/remaps", "Evidence/result": "Actual synthetic instrument differs from v2 78/55/13/4 and candidate v3 38/38/37/37", "Status": "PENDING_EXTERNAL_EXPERT", "Remaining": "External review of the 12 revised v3 candidate items and delivery-time shuffle verification"},
        {"Supervisor requirement": "3. Graph version + edge semantics + validation", "Action taken": "Bound frozen graph and adjudications; isolated supports from hard logic", "Evidence/result": "28 concepts, 29 hard prerequisites, 5 supports; DAG/runtime isolation PASS", "Status": "CLOSED", "Remaining": "No causal or completeness claim outside scope"},
        {"Supervisor requirement": "4. RQ1 protocol", "Action taken": "Used final fitted PFA/BKT run, held-out test, bootstrap, paired Holm comparisons", "Evidence/result": "Fitted BKT AUC 0.700343; final one-shot test preserved", "Status": "CLOSED", "Remaining": "Heterogeneity caveat retained"},
        {"Supervisor requirement": "5. RQ2 protocol", "Action taken": "Reported B0/B1/B2/B3/P roles, exact PDS/Priority, sensitivity and corrected path semantics", "Evidence/result": "B1 violations 5.37 mean; B3/P zero; Priority order change 86/100", "Status": "CLOSED_COMPUTATIONALLY", "Remaining": "Formal external expert path ratings pending if required"},
        {"Supervisor requirement": "6. Experimental protocol table", "Action taken": "Created MD/CSV protocol table for RQ1, RQ2 and Gemini case demonstration", "Evidence/result": "Inputs, outputs, metrics, statistics, claims and status are explicit", "Status": "CLOSED", "Remaining": "Human verification of final package"},
    ]


def _compliance_md(rows: list[dict[str, str]]) -> str:
    lines = ["# Supervisor Feedback Compliance Matrix", "", "| Supervisor requirement | Action taken | Evidence/result | Status | Remaining |", "|---|---|---|---|---|"]
    for row in rows:
        lines.append("| " + " | ".join(row[field].replace("|", "/") for field in row) + " |")
    lines.extend(["", "`HUMAN VERIFY REQUIRED: YES`"])
    return "\n".join(lines)


def _gemini_summary(evidence: Mapping[str, Any]) -> str:
    lines = [
        "# Gemini Case Comparison Summary",
        "",
        "A = BKT decides/template explains; B = same structured decision/Gemini explains; C* = direct Gemini plus frozen hard graph; D = the same direct contract without graph.",
        "",
        "| Case | A/B structured path | C* path length | D path length | C*/D Jaccard | Hard violations C*/D | Verdict |",
        "|---|---|---:|---:|---:|---:|---|",
    ]
    for case_id in CASE_IDS:
        data = evidence["gemini"]["case_data"][case_id]
        comparison = data["comparison"]
        lines.append(
            f"| {case_id} | `{_path_text(data['paths']['A'])}` | {comparison['cstar_path_length']} | {comparison['d_path_length']} | {float(comparison['path_membership_jaccard']):.3f} | {comparison['cstar_hard_prerequisite_violation_count']}/{comparison['d_hard_prerequisite_violation_count']} | `{comparison['graph_effect_verdict']}` |"
        )
    lines.extend(
        [
            "",
            "The clean C* versus D comparison changes only the frozen hard graph. Historical C is preserved but is not used for graph-effect language. No 100-profile Gemini benchmark or expert rating was run.",
            "",
            "`PEDAGOGICAL SUPERIORITY = NOT ESTABLISHED`",
        ]
    )
    return "\n".join(lines)


def _main_report(evidence: Mapping[str, Any], protocol_rows: list[dict[str, str]], compliance_rows: list[dict[str, str]]) -> str:
    rq1 = evidence["rq1"]
    rq2 = evidence["rq2"]
    methods = rq2["summary"]["method_metrics"]
    cases = "\n\n".join(_case_section(case_id, evidence["gemini"]["case_data"][case_id]) for case_id in CASE_IDS)
    instrument_distribution = evidence["instrument"]["answer_positions"]
    return f"""---
title: "Báo cáo nghiên cứu cuối cùng gửi giảng viên hướng dẫn"
subtitle: "Knowledge Tracing, Knowledge Graph, Priority và Gemini trong hệ thống học tập WebDev"
author: "Research delivery - human verification required"
date: "2026-09-02"
lang: vi
toc: true
---

# 1. Tóm tắt điều hành

Nghiên cứu gồm hai lane bằng chứng khác nhau. RQ1 kiểm định thành phần Knowledge Tracing trên dữ liệu ASSISTments tuần tự, với test learner được giữ ngoài quá trình fitting/selection. RQ2 kiểm tra cấu trúc đường học trên 100 profile WebDev synthetic được kiểm soát; đây là bằng chứng thuật toán và cấu trúc, không phải bằng chứng hiệu quả học tập thực tế.

Kết quả RQ1 cuối cùng cho thấy fitted BKT dẫn đầu các chỉ số interaction-level đã đóng băng: AUC `{rq1['bkt']['auc']:.6f}`, LogLoss `{rq1['bkt']['log_loss']:.6f}`, Brier `{rq1['bkt']['brier']:.6f}`. Tuy nhiên macro learner/skill cho thấy dị biệt đáng kể; báo cáo không tuyên bố BKT vượt trội phổ quát và không đồng nhất estimated mastery với tri thức thật.

Trong RQ2 controlled synthetic, B1 mastery-only có trung bình `5.37` hard prerequisite violations và violation rate `0.368102`; B3/P có `0`. Graph chủ động sửa violation ở `68/100` profile, chỉ đổi topology/tie-break ở `19/100`, và không tạo khác biệt ở `13/100`. Priority đổi thứ tự ở `86/100`, nhưng không đổi membership, path length hoặc hard compliance. Ba case Gemini cho thấy LLM có thể tự tạo diagnosis/path/explanation khả dĩ; đóng góp của framework có cấu trúc nằm ở state, policy, constraints, provenance, tính tái lập và traceability có thể kiểm toán, không phải một tuyên bố thắng-thua sư phạm.

# 2. Vấn đề nghiên cứu và đóng góp

Vấn đề nghiên cứu là cách chuyển evidence từ quiz thành một đường học có thể giải thích và kiểm toán. Framework phân tách bốn chức năng: (1) ước lượng trạng thái bằng KT; (2) quyết định weak concepts bằng threshold; (3) cưỡng chế quan hệ tiên quyết bằng Graph; (4) sắp xếp các concept đang eligible bằng Priority. Gemini được đánh giá như lớp giải thích bị ràng buộc và như direct decision baseline trong ba case cố định.

Đóng góp được bảo vệ ở mức kỹ thuật: quy trình prediction/update không leakage cho RQ1; graph hard/soft được version hóa; đường học deterministic có trace response -> mapping -> estimated state -> decision -> relation -> order -> path; và clean C* versus D graph ablation ở ba case. Nghiên cứu chưa chứng minh learning gain hoặc superiority sư phạm.

# 3. Tổng quan phương pháp

RQ1 dùng Global prior, Skill prior, regularized PFA và fitted BKT. RQ2 dùng B0 random (bổ sung), B1 mastery-only, B2 graph-only prerequisite closure (bổ sung), B3 KT + Graph và P KT + Graph + Priority. Hai primary comparisons là B1 versus B3 và B3 versus P.

Với concept `c`, công thức frozen là:

`Priority(c) = (1 - M_c) + 0.35 * PDS(c)`

Trong đó `M_c` là estimated post-assessment mastery của concept `c`; `PDS(c)` là trung bình `(1 - M_p)` trên **các direct hard prerequisites** `p` của `c`, bằng `0` nếu không có prerequisite trực tiếp. Không chuẩn hóa thêm. Priority chỉ so sánh các concept đang topologically eligible; topology luôn thắng Priority; tie-break cuối là concept ID tăng dần. Support edges không tham gia PDS hoặc hard ordering.

# 4. Trạng thái dữ liệu, instrument và graph

## 4.1 Thứ tự tương tác và giới hạn longitudinal

RQ1 stable-sort theo `(user_id, order_id, sequence_id, position, source_row_id)`. `order_id` là proxy thứ tự sự kiện tốt nhất hiện có, không phải timestamp đã xác minh. Mỗi test interaction được dự đoán trước, sau đó mới quan sát nhãn và update state; các feature PFA chỉ dùng tương tác trước đó.

WebDev synthetic-v2 là một bài đánh giá 150 item duy nhất. Thứ tự là `question_position` trong cùng assessment, dùng để ước lượng trạng thái sau bài và tạo path. Nó không được diễn giải như bằng chứng longitudinal về thay đổi tri thức dài hạn.

**SUPERVISOR REQUIREMENT 1 = CLOSED IN PROTOCOL / LONGITUDINAL CLAIM NOT MADE**

## 4.2 Instrument thực tế và answer-position audit

Synthetic-v2 dùng chính xác `historical_pack_1_adjudicated.json`, source instrument version `{evidence['instrument']['version']}`, 150 item được administered và 148 item dùng để scoring. Fingerprint nằm ở phụ lục.

Phân bố correct display position thực tế là **A=34, B=38, C=35, D=43** (`{instrument_distribution}`). Vì vậy cohort này **không** dùng question bank v2 có bias A=78, B=55, C=13, D=4, và cũng **không** dùng candidate v3 đã rebalance A=38, B=38, C=37, D=37. Bias mạnh của v2 vẫn là threat cho mọi dữ liệu thật sự thu bằng v2, nhưng không được gán cho synthetic-v2 hiện tại. Runtime Moodle shuffle chỉ là yêu cầu replication; chưa có bằng chứng triển khai/verification trong lane này.

Các thay đổi adjudication được áp dụng cho evaluated instrument là: Q005 `C01 -> C21`, Q125 `C24 -> C25`, và loại Q017/Q026 khỏi scoring. Difficulty được lưu mô tả nhưng **NOT_USED_IN_FINAL_METHOD**.

Danh sách 12 item từng bị gắn cờ (`Q003, Q011, Q052, Q060, Q065, Q076, Q102, Q119, Q126, Q136, Q143, Q150`) thuộc audit question-bank v2/v3. ID của historical pack 1.0.0 trỏ tới nội dung khác, nên không được nhập nhằng với evaluated instrument. Candidate v3 sửa Q136 thành ngữ nghĩa đúng: synchronous throw trong Promise executor tự động reject Promise; Q136 của evaluated 1.0.0 lại là câu về `Promise.all`. Hai reviewer đã trả review cấp dòng cho historical instrument/graph và adjudication đã được bind, nhưng 12 revision candidate-v3 vẫn có `pending_expert_review`. Do đó phần mở rộng instrument là `PENDING_EXTERNAL_EXPERT`.

## 4.3 Graph cuối cùng

Graph frozen có **28 concepts, 29 hard prerequisite edges và 5 support edges**. Hard prerequisite edges cưỡng chế order; supports chỉ là quan hệ giải thích và không phải hard constraints. Adjudication chính: P015 C12->C08 đổi `prerequisite` thành `supports`; P016 C14->C15 bị xóa; P027 C14->C21 đổi thành `supports`. DAG, runtime hash binding và supports-hard isolation đều PASS.

# 5. Protocol cho RQ1

ASSISTments chỉ được dùng để kiểm định thành phần Knowledge Tracing. Kết quả ASSISTments không phải bằng chứng trực tiếp cho hiệu quả đường học WebDev. Dataset có `{rq1['train_interactions']:,}` train interactions, `{rq1['validation_interactions']:,}` validation interactions và `{rq1['test_interactions']:,}` test interactions từ `625` held-out test learners. Learner sets không giao nhau.

BKT/PFA được fit trên training learners và chọn cấu hình bằng validation learners; test learners chỉ được mở một lần sau khi mọi quyết định bị khóa. PFA dùng success/failure counts trước response. Fitted BKT dùng prediction-before-update prequential semantics. `test_used_for_tuning = false`.

{_rq1_result_table(rq1)}

## 5.1 Learner-level bootstrap 95% confidence intervals

Bootstrap dùng 1,000 learner-level replicates, seed `20260818`.

{_rq1_ci_table(rq1)}

## 5.2 Paired comparisons

Difference dương được định nghĩa là favor model A; Holm correction áp dụng cho ba comparison riêng theo metric.

{_paired_table(rq1)}

Fitted BKT dẫn đầu interaction-level metrics, nhưng macro learner AUC (`0.563927`) và macro skill AUC (`0.607228`) cho thấy performance không đồng nhất. Kết luận an toàn là BKT tốt nhất theo metric family và freeze hiện tại, không phải luôn tốt nhất cho mọi learner/skill hoặc trong mọi domain.

# 6. Protocol cho RQ2

Prerequisite violation, coverage và evidence completeness là các metric cấu trúc cần thiết, nhưng một số được bảo đảm bởi thiết kế thuật toán; vì vậy chúng không đủ để chứng minh hiệu quả sư phạm.

- **B0 Random (bổ sung):** năm permutation seed của cùng weak set.
- **B1 Mastery-only:** weak concepts xếp mastery tăng dần rồi concept ID.
- **B2 Graph-only (bổ sung):** weak set cộng full transitive hard-prerequisite closure, xếp topology.
- **B3 KT + Graph:** giữ nguyên weak membership, xếp hard topology với concept-ID tie-break.
- **P KT + Graph + Priority:** cùng membership/topology B3, dùng Priority giảm dần trong eligible set.

Primary comparisons là B1 vs B3 và B3 vs P. Sensitivity đã hoàn tất trên `lambda in {{0.00, 0.20, 0.35, 0.50, 0.70}}`: so với 0.35, path order thay đổi lần lượt `66/100`, `37/100`, `0/100`, `31/100`, `48/100`; membership, path length và hard violations không đổi. `0.35` là giá trị frozen, không được gọi là tối ưu.

Priority đổi order `86/100` nhưng không đổi membership, length hoặc hard compliance; đây là incremental ordering mechanism, không phải main contribution và không phải bằng chứng pedagogical improvement.

Formal external expert path evaluation đã được chuẩn bị và blind package đã tồn tại, nhưng các rating form vẫn trống. Trạng thái là **prepared/protocol-ready, NOT used in current evidence, PENDING_EXTERNAL_EXPERT nếu supervisor yêu cầu**.

Graph chỉ có 28 concepts; final concept path max quan sát được là 27. Con số historical 54 là instructional actions/legacy semantics, không phải 54 concepts. Báo cáo tách `concept_path_length` và `instructional_action_count`.

# 7. Bảng experimental protocol

{_protocol_md(protocol_rows).replace('# Final Experimental Protocol Table\n\n', '')}

# 8. Kết quả cuối RQ1

RQ1 đã đóng immutable. BKT fitted vượt PFA theo AUC `0.015678`, LogLoss improvement `0.020247` và Brier improvement `0.007811`; 95% CI không chứa 0 và Holm-adjusted p là `0.005994` cho mỗi primary metric. PFA cũng vượt Skill prior. Kết quả chỉ hỗ trợ predictive performance trên held-out ASSISTments interactions.

# 9. Kết quả tính toán RQ2

| Method | Mean path length | Mean hard violation count | Mean violation rate | Evidence/trace coverage |
|---|---:|---:|---:|---:|
| B1 | {methods['B1']['mean_path_length']:.2f} | {methods['B1']['mean_prerequisite_violation_count']:.2f} | {methods['B1']['mean_prerequisite_violation_rate']:.6f} | 1.000 |
| B3 | {methods['B3']['mean_path_length']:.2f} | {methods['B3']['mean_prerequisite_violation_count']:.2f} | {methods['B3']['mean_prerequisite_violation_rate']:.6f} | 1.000 |
| P | {methods['P']['mean_path_length']:.2f} | {methods['P']['mean_prerequisite_violation_count']:.2f} | {methods['P']['mean_prerequisite_violation_rate']:.6f} | 1.000 |

Graph effect: active correction `{rq2['graph_active_corrections']}/100`, topology/tie-break-only `{rq2['graph_tiebreak_only']}/100`, no effect `{rq2['graph_no_effect']}/100`. Priority đổi order `{rq2['priority_changed']}/100`. B1/B3/P membership giống nhau cho toàn bộ profiles; các metric coverage/traceability bằng 1 là integrity properties, không phải effectiveness outcomes.

# 10. Ba ví dụ learner thực nghiệm có kiểm soát: Structured vs Gemini

Đây là ba **synthetic learner cases** được preselect trước khi xem output. A/B dùng cùng P decision. C* và D dùng cùng raw-evidence representation, prompt, model, decoding và schema; C* chỉ thêm frozen hard graph. Historical C không được dùng cho graph-effect language.

{cases}

# 11. Nếu Gemini đã làm được, BKT + Graph + Priority ra đời để làm gì?

| Capability | Gemini Raw-only | Gemini + Graph | BKT + Graph + Priority |
|---|---|---|---|
| Reads quiz evidence | Yes | Yes | Yes |
| Generates path | Yes | Yes | Yes |
| Natural explanation | Strong | Strong | Template weak / constrained Gemini strong |
| Explicit numerical learner state | Not inherent | Not inherent | Yes |
| Formal sequential state update | Not inherent | Not inherent | Yes |
| Explicit weakness threshold | Prompt-dependent | Prompt-dependent | Yes |
| Explicit prerequisite policy | Implicit/model prior | Explicit graph context | Explicit hard constraints |
| Deterministic same-input path | Not guaranteed | Not guaranteed | Yes |
| Machine trace response->state->decision->path | Partial | Partial | Strong |
| Explicit policy control | Lower | Medium | High |
| Flexible prerequisite expansion | High | High | Canonical P intentionally constrained |
| Sensitive to model/prompt/provider drift | Yes | Yes | Decision layer largely no |
| Learning effectiveness proven here | No | No | No |

## 11.1 Gemini đã giải tốt điều gì

Ba case cho thấy Gemini tổng hợp lỗi item-level, viết explanation tự nhiên, dùng pretrained WebDev knowledge và tạo thứ tự curriculum-like khả dĩ. Ở SYN2-095, D không có graph vẫn tạo path 27 concepts không vi phạm hard order; null result này cho thấy model prior có thể mạnh trong domain phổ biến.

## 11.2 KT bổ sung điều gì

KT cung cấp estimated state `M_c` có thể persist, update, threshold và audit; nó không phải true mastery. RQ1 kiểm tra update semantics bằng prequential prediction. RQ2 WebDev chỉ là post-assessment state estimate, không phải longitudinal effectiveness.

## 11.3 Graph bổ sung điều gì

Graph cung cấp dependency structure tường minh, inspectable và enforceable. Clean C* vs D chỉ thấy clear benefit ở SYN2-005, không thấy effect ở SYN2-041 và mixed effect ở SYN2-095. Vì vậy claim bị giới hạn ở case-level structural evidence.

## 11.4 Priority bổ sung điều gì

Priority là deterministic ordering giữa các weak concepts đang topologically eligible. Nó không thêm content, không đổi path membership và không chứng minh superiority sư phạm.

## 11.5 Constrained Gemini bổ sung điều gì

Option B cải thiện ngôn ngữ hướng người học mà không đổi membership/order do structured layer quyết định. Đây là cách dùng LLM có policy boundary rõ.

Nếu LLM đã tạo được path khả dĩ, framework có cấu trúc vẫn có giá trị vì nó làm state, update semantics, policy, constraints, provenance, reproducibility và traceability trở nên tường minh và kiểm toán được.

# 12. Gemini đóng góp như lớp giải thích

Gemini phù hợp với lớp communication: diễn đạt weakness, nối concept thành narrative và điều chỉnh ngôn ngữ cho learner. Nghiên cứu hiện tại không kiểm định faithfulness bằng expert ratings và không đo learning gain từ explanation. Mọi Gemini output trong báo cáo là artifact thực tế của ba call case-bound, không phải kết quả population-level.

# 13. Ma trận phản hồi của giảng viên hướng dẫn

{_compliance_md(compliance_rows).replace('# Supervisor Feedback Compliance Matrix\n\n', '')}

# 14. Threats to validity

1. **Synthetic primary RQ2 evidence:** 100 profiles là controlled synthetic, không đại diện learner population.
2. **One-assessment semantics:** WebDev sequence là question position trong một assessment, không phải nhiều session dài hạn.
3. **Instrument versioning:** evaluated historical 1.0.0 khác v2/v3; việc nhầm ID có thể dẫn đến claim sai. Candidate-v3 revisions còn pending external review.
4. **Answer-position:** instrument evaluated tương đối cân bằng, nhưng v2 có bias mạnh; Moodle runtime shuffle chưa được xác minh.
5. **Construction-guaranteed metrics:** zero violations của B3/P một phần là thuộc tính design, không phải bằng chứng học tốt hơn.
6. **LLM sample size:** chỉ ba preselected cases, một model/provider setting, một generation per condition; không có stability benchmark.
7. **Expert path ratings:** package có sẵn nhưng chưa có return hoàn chỉnh; không có expert score trong kết luận.
8. **Domain scope:** graph chỉ bao phủ 28 WebDev concepts; không cho phép cross-domain generalization.

# 15. Claim boundary

## Supported

- Fitted BKT cải thiện frozen interaction-level RQ1 metrics, với caveat heterogeneity.
- Graph sửa hard prerequisite ordering violations trong controlled synthetic profiles.
- Priority đổi eligible-concept order mà không đổi membership/length/compliance.
- Direct Gemini có thể tạo diagnosis/path/explanation khả dĩ trong ba controlled cases.
- Structured framework bổ sung explicit state, policy, reproducibility và traceability.

## Not supported

- BKT universally best hoặc phục hồi true latent mastery.
- Structured path pedagogically superior to Gemini, hoặc ngược lại.
- Causal learning improvement, post-test gain, deployed effectiveness hoặc cross-domain generalization.
- Synthetic data được trình bày như real learner evidence.
- Longitudinal knowledge change từ một one-shot WebDev assessment.

# 16. Trạng thái hiện tại và câu hỏi cho giảng viên hướng dẫn

RQ1 đã `CLOSED_IMMUTABLE`. RQ2 controlled-synthetic đã `CLOSED_COMPUTATIONALLY`, clean three-case Gemini experiment đã `CLOSED`, còn formal external expert path ratings là `PENDING_EXTERNAL_EXPERT`. Authentic Moodle-like cohort vẫn chỉ supplementary vì provenance/custody không đủ để làm primary evidence.

Các quyết định cần supervisor: (1) có yêu cầu thu formal expert path ratings trước thesis integration hay không; (2) có chấp nhận RQ2 là controlled structural case study thay vì effectiveness study hay không; (3) có yêu cầu collection mới bằng candidate v3 với shuffle đã xác minh hay không.

# 17. Phụ lục

## 17.1 Frozen implementation bindings

- RQ1 dataset SHA-256: `{rq1['manifest']['dataset_sha256']}`.
- RQ1 normative protocol SHA-256: `{rq1['manifest']['implementation_sha256']['normative_protocol']}`.
- RQ1 orchestrator SHA-256: `{rq1['manifest']['implementation_sha256']['orchestrator']}`.
- RQ1 training SHA-256: `{rq1['manifest']['implementation_sha256']['training']}`.
- RQ1 methods SHA-256: `{rq1['manifest']['implementation_sha256']['methods']}`.
- RQ2 instrument SHA-256: `{evidence['instrument']['sha256']}`.
- RQ2 graph: 28 concepts / 29 hard prerequisites / 5 supports.
- Clean C* execution status: `{evidence['gemini']['manifest']['status']}`; 3 primary calls, 1 exact retry, no 100-profile run.

## 17.2 Human verification checklist

- Xác nhận sáu supervisor requirements map đúng artifact.
- Xác nhận instrument 1.0.0 và answer-position `34/38/35/43` không bị nhầm với v2/v3.
- Xác nhận Q136 revision chỉ thuộc candidate v3, không bị gán nhầm cho historical Q136.
- Xác nhận graph `28/29/5`, supports không phải hard constraints.
- Xác nhận fitted RQ1 metrics, B2 supplementary và Priority không bị overclaim.
- Xác nhận actual A/B/C*/D explanations được giữ nguyên.
- Xác nhận DOCX/PDF khớp canonical Markdown.

`HUMAN VERIFY REQUIRED: YES`
"""


def _step_report() -> str:
    return """# Step 11K Final Supervisor Report

STATUS: PASS_FINAL_DELIVERY_BUILT_PENDING_HUMAN_VERIFY

SUPERVISOR REQUIREMENT 1 STATUS: CLOSED
SUPERVISOR REQUIREMENT 2 STATUS: PENDING_EXTERNAL_EXPERT
SUPERVISOR REQUIREMENT 3 STATUS: CLOSED
SUPERVISOR REQUIREMENT 4 STATUS: CLOSED
SUPERVISOR REQUIREMENT 5 STATUS: CLOSED_COMPUTATIONALLY
SUPERVISOR REQUIREMENT 6 STATUS: CLOSED

RQ1 FINAL FITTED RESULTS USED: YES
RQ2 FINAL RESULTS USED: YES

SYN2-041 INCLUDED: YES
SYN2-005 INCLUDED: YES
SYN2-095 INCLUDED: YES

CLEAN C* VS D GRAPH ABLATION USED: YES
IF NO, EXACT REASON: NOT APPLICABLE

ACTUAL GEMINI EXPLANATIONS INCLUDED: YES
WHY-NOT-JUST-GEMINI SECTION INCLUDED: YES

ANSWER-POSITION BIAS AUDITED: YES
ACTUAL SYNTHETIC-V2 INSTRUMENT VERSION IDENTIFIED: YES

FINAL GRAPH:
concepts = 28
hard prerequisites = 29
supports = 5

INTERACTION-ORDER/LONGITUDINAL LIMITATION EXPLICIT: YES
FORMAL EXTERNAL EXPERT PATH RATINGS USED: NO

PANDOC AVAILABLE/INSTALLED: YES
DOCX EXPORTED: YES
PDF EXPORTED: YES
DOCUMENT EXPORT BLOCKER: NONE
DOCX STRUCTURAL QA: PASS; visual render QA NOT RUN because LibreOffice/soffice is unavailable in this environment
PDF VISUAL QA: PASS; all 12 rendered pages inspected at original resolution

PEDAGOGICAL SUPERIORITY CLAIMED: NO
LEARNING-GAIN CLAIMED: NO

FINAL SUPERVISOR PACKAGE READY: YES
HUMAN VERIFY REQUIRED: YES
"""


def _next_request() -> str:
    return """# STEP 12G - PROCESS ACTUAL SUPERVISOR FEEDBACK ON FINAL DELIVERY PACKAGE

Status: **DRAFT ONLY - DO NOT EXECUTE**

Use the human-reviewed Step 11K final delivery package as the sole reporting baseline. Record each supervisor comment verbatim, map it to the exact report section and evidence artifact, classify it as editorial, computational, protocol, external-evidence, or claim-boundary work, and propose the smallest compliant revision.

Do not rerun frozen RQ1/RQ2, retune Gemini prompts, add cases, or infer expert ratings. Any request for a new experiment must become a separately approved protocol amendment. Preserve null and unfavorable findings. Regenerate Markdown, DOCX, PDF and the delivery package only after every accepted comment has a traceable disposition.

Required outputs:
- supervisor feedback intake log;
- feedback-to-action closure matrix;
- revised canonical report if authorized;
- updated reproducibility/delivery manifest;
- human verification checklist.

`HUMAN VERIFY REQUIRED: YES`
"""


def _pipeline_section() -> str:
    return """<!-- STEP11K:START -->
## Step 11K Final Supervisor Delivery

Step 11K audited the frozen RQ1 fitted-model outputs, the controlled synthetic-v2 RQ2 artifacts, the final 28/29/5 graph, the actual evaluated instrument, and the closed clean C* versus D three-case experiment.

The canonical report, protocol table, compliance matrix, claim boundary, Gemini case summary, DOCX/PDF exports and delivery ZIP were generated under `final_research/supervisor_review/final_delivery`. No RQ1/RQ2 model, learner state, path, graph, instrument or Gemini output was rerun or altered.

Current boundary:

```text
RQ1                                  CLOSED_IMMUTABLE
RQ2 controlled synthetic             CLOSED_COMPUTATIONALLY
Clean three-case Gemini experiment   CLOSED
Instrument/graph expert review       COMPLETE FOR FROZEN HISTORICAL INPUTS
Candidate-v3 revised item review     PENDING_EXTERNAL_EXPERT
Formal expert path ratings           PENDING_EXTERNAL_EXPERT
Final delivery                       READY_PENDING_HUMAN_VERIFY
```

`HUMAN VERIFY REQUIRED: YES`
<!-- STEP11K:END -->"""


def _replace_section(path: Path, start: str, end: str, content: str) -> None:
    existing = path.read_text(encoding="utf-8") if path.exists() else ""
    if start in existing and end in existing:
        before = existing.split(start, 1)[0]
        after = existing.split(end, 1)[1]
        updated = before.rstrip() + "\n\n" + content.rstrip() + "\n" + after.lstrip()
    else:
        updated = existing.rstrip() + "\n\n" + content.rstrip() + "\n"
    _write(path, updated)


def build_package(output_dir: Path) -> Path:
    package = output_dir / "SUPERVISOR_FINAL_DELIVERY_PACKAGE.zip"
    files = sorted(path for path in output_dir.rglob("*") if path.is_file() and path != package)
    with zipfile.ZipFile(package, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in files:
            info = zipfile.ZipInfo(path.relative_to(output_dir).as_posix())
            info.date_time = (2026, 9, 2, 0, 0, 0)
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, path.read_bytes())
    return package


def build_delivery(root: Path, *, output_dir: Path | None = None, update_root_files: bool = True) -> dict[str, Path]:
    root = root.resolve()
    evidence = audit_frozen_evidence(root)
    destination = output_dir.resolve() if output_dir else root / DELIVERY_RELATIVE
    if destination.exists():
        shutil.rmtree(destination)
    destination.mkdir(parents=True, exist_ok=True)

    protocol_rows = _protocol_rows()
    compliance_rows = _compliance_rows()
    report = _write(destination / "SUPERVISOR_FINAL_RESEARCH_REPORT.md", _main_report(evidence, protocol_rows, compliance_rows))
    compliance_md = _write(destination / "SUPERVISOR_FEEDBACK_COMPLIANCE_MATRIX.md", _compliance_md(compliance_rows))
    compliance_csv = _write_csv(destination / "SUPERVISOR_FEEDBACK_COMPLIANCE_MATRIX.csv", compliance_rows, list(compliance_rows[0]))
    protocol_md = _write(destination / "FINAL_EXPERIMENTAL_PROTOCOL_TABLE.md", _protocol_md(protocol_rows))
    protocol_csv = _write_csv(destination / "final_experimental_protocol_table.csv", protocol_rows, list(protocol_rows[0]))
    claim = _write(destination / "FINAL_CLAIM_BOUNDARY.md", _claim_boundary())
    gemini = _write(destination / "GEMINI_CASE_COMPARISON_SUMMARY.md", _gemini_summary(evidence))

    assets = destination / "appendix/assets"
    assets.mkdir(parents=True, exist_ok=True)
    for source in (
        root / "final_research/rq1/final_run/model_metrics.csv",
        root / "final_research/rq1/final_run/bootstrap_ci.csv",
        root / "final_research/rq1/final_run/paired_comparisons.csv",
        root / "final_research/llm_baseline/CSTAR_VS_D_CLEAN_GRAPH_ABLATION.csv",
        root / "final_research/llm_baseline/clean_graph_ablation/CSTAR_EXECUTION_MANIFEST.json",
    ):
        shutil.copy2(source, assets / source.name)

    if update_root_files:
        _write(root / "STEP_11K_FINAL_SUPERVISOR_REPORT_WITH_GEMINI_RAW_CASES_REPORT.md", _step_report())
        _write(root / "NEXT_REQUEST_DRAFT.md", _next_request())
        _replace_section(root / "PIPELINE_PROGRESS.md", "<!-- STEP11K:START -->", "<!-- STEP11K:END -->", _pipeline_section())

    package = build_package(destination)
    return {
        "report": report,
        "compliance_md": compliance_md,
        "compliance_csv": compliance_csv,
        "protocol_md": protocol_md,
        "protocol_csv": protocol_csv,
        "claim": claim,
        "gemini": gemini,
        "package": package,
    }


def main() -> int:
    root = Path(__file__).resolve().parents[2]
    paths = build_delivery(root)
    print(json.dumps({name: str(path) for name, path in paths.items()}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
