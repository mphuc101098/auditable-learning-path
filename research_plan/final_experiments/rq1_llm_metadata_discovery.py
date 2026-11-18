"""One-shot metadata-only ShopAIKey model discovery for Step 12L-XB."""
from __future__ import annotations

import json
import ssl
import time
import urllib.error
import urllib.request
from pathlib import Path

from research_plan.final_experiments import rq1_llm_chat_gate as gate

ENDPOINT = "https://api.shopaikey.com/v1/models"
RECEIPT = "GPT_MODEL_METADATA_CALL_RECEIPT.json"
RESPONSE = "GPT_MODEL_DISCOVERY_RESPONSE.json"


def freeze(path: Path, value: dict) -> None:
    with path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(value, ensure_ascii=False, indent=2,
                                allow_nan=False) + "\n")


def discover(root: Path) -> Path:
    root = Path(root).resolve()
    output = root / gate.OUTPUT
    response_path = output / RESPONSE
    if response_path.exists():
        return response_path
    config, key = gate.read_configuration(root)
    receipt_path = output / RECEIPT
    if receipt_path.exists():
        raise gate.GateError("METADATA_DISPATCH_RESERVED; REPLAY_FORBIDDEN")
    freeze(receipt_path, {
        "purpose": "GPT model identity metadata audit only",
        "endpoint": ENDPOINT,
        "method": "GET",
        "reserved_at": gate.now(),
        "credential_variable": config["credential_variable"],
        "credential_value_persisted": False,
        "request_body_present": False,
        "learner_data_transmitted": False,
        "learner_inference_call": False,
        "retry_limit": 0,
    })
    request = urllib.request.Request(
        ENDPOINT, method="GET",
        headers={"Authorization": f"Bearer {key}", "Accept": "application/json"})
    opener = urllib.request.build_opener(
        gate.NoRedirect(), urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    started = time.perf_counter()
    status = None
    headers = {}
    try:
        with opener.open(request, timeout=60) as response:
            status = response.status
            allowed = {"content-type", "date", "x-request-id", "cf-ray", "server"}
            headers = {name.lower(): value for name, value in response.headers.items()
                       if name.lower() in allowed}
            text = response.read().decode("utf-8").replace(key, "[REDACTED]")
        payload = json.loads(text)
        terminal = "METADATA_RESPONSE_RECEIVED"
    except urllib.error.HTTPError as exc:
        status = exc.code
        text = exc.read().decode("utf-8", errors="replace").replace(key, "[REDACTED]")
        try:
            payload = json.loads(text)
        except ValueError:
            payload = {"error": "HTTP error body was not JSON"}
        terminal = "METADATA_HTTP_ERROR"
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        payload = {"error_type": type(exc).__name__, "outcome": "uncertain"}
        terminal = "METADATA_NETWORK_OUTCOME_UNCERTAIN"
    freeze(response_path, {
        "purpose": "GPT model identity metadata audit only",
        "endpoint": ENDPOINT,
        "method": "GET",
        "terminal_status": terminal,
        "http_status": status,
        "response_headers": headers,
        "response": payload,
        "latency_ms": round((time.perf_counter() - started) * 1000, 3),
        "credential_value_persisted": False,
        "request_body_present": False,
        "learner_data_transmitted": False,
        "learner_inference_call": False,
        "metadata_calls": 1,
    })
    return response_path


if __name__ == "__main__":
    path = discover(Path(__file__).resolve().parents[2])
    result = json.loads(path.read_text(encoding="utf-8"))
    print(json.dumps({
        "terminal_status": result["terminal_status"],
        "http_status": result["http_status"],
        "metadata_calls": result["metadata_calls"],
        "learner_inference_call": result["learner_inference_call"],
    }, separators=(",", ":")))
