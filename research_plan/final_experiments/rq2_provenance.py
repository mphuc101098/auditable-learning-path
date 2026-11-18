"""RQ2 provenance helpers that reconstruct, but never reinterpret, source artifacts."""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path
from typing import Mapping


def build_administered_instrument(pack_path: Path, simulator_path: Path) -> dict[str, object]:
    pack = json.loads(pack_path.read_text(encoding="utf-8"))
    questions = pack.get("questions")
    if not isinstance(questions, list) or not questions:
        raise ValueError("source pack has no questions")
    answer_key = _extract_answer_key(simulator_path)
    item_ids = {str(item.get("item_id", "")) for item in questions}
    if item_ids != set(answer_key):
        raise ValueError("answer key does not match source-pack item IDs")

    items: list[dict[str, object]] = []
    for question in sorted(questions, key=lambda item: int(item["position"])):
        item_id = str(question["item_id"])
        options = question.get("options")
        if not isinstance(options, list) or len(options) < 2:
            raise ValueError(f"invalid options for {item_id}")
        option_keys = {str(option["key"]) for option in options}
        if answer_key[item_id] not in option_keys:
            raise ValueError(f"answer key is outside options for {item_id}")
        items.append(
            {
                "position": int(question["position"]),
                "item_id": item_id,
                "concept_ids": [int(value) for value in question.get("concept_ids", [])],
                "difficulty": str(question["difficulty"]),
                "type": str(question.get("type", "multichoice_single")),
                "stem": str(question["question"]),
                "options": [
                    {"key": str(option["key"]), "text": str(option["text"])}
                    for option in options
                ],
                "correct": answer_key[item_id],
            }
        )
    return {
        "schemaVersion": "1.0.0",
        "instrumentVersion": str(pack.get("pack_version", "1.0.0")),
        "instrumentRole": "exact synthetic-cohort administered option order and simulator answer key",
        "source": {
            "classification": "SYNTHETIC",
            "packPath": str(pack_path.resolve()),
            "packSha256": sha256_file(pack_path),
            "simulatorPath": str(simulator_path.resolve()),
            "simulatorSha256": sha256_file(simulator_path),
        },
        "items": items,
    }


def write_administered_instrument(
    pack_path: Path,
    simulator_path: Path,
    output_path: Path,
) -> str:
    payload = build_administered_instrument(pack_path, simulator_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return sha256_file(output_path)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _extract_answer_key(simulator_path: Path) -> dict[str, str]:
    tree = ast.parse(simulator_path.read_text(encoding="utf-8"), filename=str(simulator_path))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "ANSWER_KEY"
            for target in node.targets
        ):
            value = ast.literal_eval(node.value)
            if not isinstance(value, Mapping):
                break
            return {str(key): str(answer) for key, answer in value.items()}
    raise ValueError("simulator ANSWER_KEY literal is missing")
