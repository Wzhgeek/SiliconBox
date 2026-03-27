from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request


BASE = "http://127.0.0.1:8000/api/v1"


def request(method: str, path: str, payload: dict | None = None, timeout: int = 180):
    data = None
    headers = {"Content-Type": "application/json"}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            text = raw.decode("utf-8", errors="replace")
            if not text:
                return resp.status, None, dict(resp.headers)
            try:
                return resp.status, json.loads(text), dict(resp.headers)
            except json.JSONDecodeError:
                return resp.status, text, dict(resp.headers)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(body)
        except Exception:
            parsed = body
        return exc.code, parsed, dict(exc.headers)


def dump(title: str, payload) -> None:
    print(f"\n[{title}]")
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def main() -> int:
    status, health, _ = request("GET", "/health")
    dump("health", {"status": status, "body": health})
    if status != 200:
        return 1

    project_name = f"Real Smoke {int(time.time())}"
    status, project_resp, _ = request(
        "POST",
        "/projects",
        {
            "name": project_name,
            "scenario_type": "case_reasoning",
            "description": "real smoke test",
            "demo_dataset_code": "case_demo_001",
        },
    )
    dump("create_project", {"status": status, "body": project_resp})
    if status != 200:
        return 1
    project_id = project_resp["data"]["id"]

    status, import_resp, _ = request(
        "POST",
        f"/projects/{project_id}/documents/import-demo",
        {"demo_dataset_code": "case_demo_001"},
    )
    dump("import_demo", {"status": status, "body": import_resp})
    if status != 200:
        return 1

    status, extract_resp, _ = request(
        "POST",
        f"/projects/{project_id}/extract",
        {"provider": "rule"},
    )
    dump("extract_rule", {"status": status, "body": extract_resp})
    if status != 200:
        return 1

    status, agents_resp, _ = request(
        "POST",
        f"/projects/{project_id}/agents/init",
        {"provider": "rule"},
    )
    dump(
        "agents_init",
        {
            "status": status,
            "body": agents_resp,
        },
    )
    if status != 200:
        return 1

    status, sim_resp, _ = request(
        "POST",
        f"/projects/{project_id}/simulations",
        {"run_name": "real_smoke_run", "max_rounds": 1, "provider": "llm"},
        timeout=300,
    )
    dump("simulation_create", {"status": status, "body": sim_resp})
    if status != 200:
        return 1
    run_id = sim_resp["data"]["run_id"]

    status, sim_detail, _ = request("GET", f"/projects/{project_id}/simulations/{run_id}")
    dump(
        "simulation_detail",
        {
            "status": status,
            "scenario": sim_detail.get("data", {}).get("scenario") if isinstance(sim_detail, dict) else None,
            "run_summary": sim_detail.get("data", {}).get("run", {}).get("summary_json") if isinstance(sim_detail, dict) else None,
            "event_sources": [
                {
                    "event_code": item.get("event_code"),
                    "decision_source": (item.get("payload_json") or {}).get("decision_source"),
                    "plan_source_method": (item.get("payload_json") or {}).get("plan_source_method"),
                    "reflection_source_method": (item.get("payload_json") or {}).get("reflection_source_method"),
                }
                for item in (sim_detail.get("data", {}).get("events") or [])
            ]
            if isinstance(sim_detail, dict)
            else None,
        },
    )
    if status != 200:
        return 1

    status, report_resp, _ = request(
        "POST",
        f"/projects/{project_id}/reports",
        {"run_id": run_id, "report_type": "summary", "title": "Real Smoke Report"},
        timeout=300,
    )
    dump("report_create", {"status": status, "body": report_resp})
    if status != 200:
        return 1
    report_id = report_resp["data"]["report_id"]

    status, report_detail, _ = request("GET", f"/projects/{project_id}/reports/{report_id}")
    dump(
        "report_detail",
        {
            "status": status,
            "body": (report_detail.get("data", {}).get("report_json") if isinstance(report_detail, dict) else report_detail),
        },
    )

    status, _, headers = request(
        "GET",
        f"/projects/{project_id}/reports/{report_id}/download?format=pdf",
    )
    dump("report_pdf", {"status": status, "headers": headers})

    status, llm_calls, _ = request("GET", "/observability/llm-calls")
    dump(
        "llm_calls",
        {
            "status": status,
            "sample": (llm_calls.get("data", [])[:8] if isinstance(llm_calls, dict) else llm_calls),
        },
    )

    status, metrics, _ = request("GET", f"/observability/simulations/{run_id}/metrics")
    dump("simulation_metrics", {"status": status, "body": metrics})
    return 0


if __name__ == "__main__":
    sys.exit(main())
