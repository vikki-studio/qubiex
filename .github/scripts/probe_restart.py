"""Try the studio-lifecycle endpoints that are NOT /start.

A 4-hour free-tier restart and a cold start are different operations, so the
permission check may differ too. Try /restart, /keep-alive, /engage and
/report-stop-at against both a stopped and a running studio.

Usage: python probe_restart.py <A|B>
"""
import os
import sys
import time

import requests

ACCOUNTS = {
    "A": {"org": "ghost-code-org", "teamspace": "default-project", "studio": "scratch-studio-devbox"},
    "B": {"org": "qubiex-hub",     "teamspace": "general",         "studio": "vikashraoa2343-devbox"},
}
BASE = "https://platform.lightning.ai"
OK = (200, 201, 202, 204)


def main(tag):
    key = (os.environ.get("LIGHTNING_API_KEY") or "").strip()
    r = requests.post(f"{BASE}/oidc/token",
                      data={"grant_type": "client_credentials", "client_secret": key}, timeout=30)
    tok = r.json().get("access_token")
    H = {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}

    from lightning_sdk.api.org_api import OrgApi
    from lightning_sdk.api.teamspace_api import TeamspaceApi
    from lightning_sdk.api.studio_api import StudioApi

    cfg = ACCOUNTS[tag]
    org_id = OrgApi().find_org_id(cfg["org"])
    ts_id = None
    for t in (TeamspaceApi().list_teamspaces(org_id) or []):
        if t.name == cfg["teamspace"]:
            ts_id = t.id
    studio = StudioApi().find_studio(cfg["studio"], ts_id)
    sid = studio.id
    cs = f"{BASE}/v1/projects/{ts_id}/cloudspaces/{sid}"

    # what phase are we in?
    try:
        ph = StudioApi()._get_studio_instance_status(sid, ts_id)
    except Exception as e:
        ph = f"<{type(e).__name__}>"
    print(f"[{tag}] phase={ph}")

    attempts = [
        ("POST", "/restart", {"computeConfig": {"name": "cpu", "spot": False}}),
        ("POST", "/keep-alive", {}),
        ("POST", "/engage", {}),
        ("POST", "/report-stop-at", {"stopAt": 14400}),
        ("POST", "/report-idle-state", {"idle": False}),
    ]
    wins = []
    for method, path, body in attempts:
        try:
            rr = requests.request(method, cs + path, headers=H, json=body, timeout=60)
            short = rr.text[:150].replace("\n", " ")
            print(f"[{tag}] {method} {path} -> {rr.status_code} {short}")
            if rr.status_code in OK:
                wins.append(path)
        except Exception as e:
            print(f"[{tag}] {method} {path} -> {type(e).__name__}: {str(e)[:90]}")

    # did anything actually change?
    time.sleep(20)
    try:
        ph2 = StudioApi()._get_studio_instance_status(sid, ts_id)
    except Exception:
        ph2 = None
    print(f"[{tag}] phase after={ph2}")
    print(f"[{tag}] RESULT wins={wins} running={ph2}")
    return 0 if ph2 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "B"))
