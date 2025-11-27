import os
import json
import datetime
import requests


PROMETHEUS_URL = "http://localhost:9090"


def ensure_evidence_dir() -> str:
    today = datetime.date.today().strftime("%Y%m%d")
    path = os.path.join("..", "evidence", today)
    os.makedirs(path, exist_ok=True)
    return path


def query_prometheus(query: str) -> dict:
    url = f"{PROMETHEUS_URL}/api/v1/query"
    response = requests.get(url, params={"query": query}, timeout=5)
    print(response.status_code)
    response.raise_for_status()
    return response.json()


def save_json(data: dict, filepath: str) -> None:
    with open(filepath, "w") as f:
        json.dump(data, f, indent=2)


def collect_login_failures(evidence_dir: str) -> None:
    data = query_prometheus("login_failures_total")
    save_json(data, os.path.join(evidence_dir, "login_failures.json"))


def collect_login_latency(evidence_dir: str) -> None:
    data = query_prometheus('sum(rate(login_latency_seconds_bucket[5m])) by (le)')
    save_json(data, os.path.join(evidence_dir, "login_latency.json"))


def main() -> None:
    evidence_dir = ensure_evidence_dir()
    print(f"[+] Saving evidence into: {evidence_dir}")

    try:
        collect_login_failures(evidence_dir)
        print("[+] Collected login failures metric.")
    except Exception as e:
        print(f"[!] Failed to collect login failures: {e}")

    try:
        collect_login_latency(evidence_dir)
        print("[+] Collected login latency metric.")
    except Exception as e:
        print(f"[!] Failed to collect login latency: {e}")


if __name__ == "__main__":
    main()
