"""Hit the Lightning REST API directly with the service-account key and print
the real error bodies (the SDK swallows them into a bare '403').

Usage: python probe_rest.py <A|B>
"""
import os
import sys

import requests

ACCOUNTS = {
    "A": {"org": "ghost-code-org", "teamspace": "default-project", "studio": "scratch-studio-devbox"},
    "B": {"org": "qubiex-hub",     "teamspace": "general",         "studio": "vikashraoa2343-devbox"},
}
BASE = "https://platform.lightning.ai"


def main(tag):
    key = (os.environ.get("LIGHTNING_API_KEY") or "").strip()
    if not key:
        print(f"::error::no key for {tag}")
        return 1

    r = requests.post(f"{BASE}/oidc/token",
                      data={"grant_type": "client_credentials", "client_secret": key}, timeout=30)
    print(f"[{tag}] token HTTP {r.status_code}")
    tok = r.json().get("access_token")
    if not tok:
        print(f"[{tag}] body={r.text[:300]}")
        return 1
    H = {"Authorization": f"Bearer {tok}"}

    # who are we?
    for path in ("/v1/auth/whoami", "/v1/user", "/v1/orgs"):
        rr = requests.get(BASE + path, headers=H, timeout=30)
        print(f"[{tag}] GET {path} -> {rr.status_code} {rr.text[:160]}")

    # resolve ids via SDK (works fine)
    from lightning_sdk.api.org_api import OrgApi
    from lightning_sdk.api.teamspace_api import TeamspaceApi
    from lightning_sdk.api.studio_api import StudioApi

    cfg = ACCOUNTS[tag]
    org_id = OrgApi().find_org_id(cfg["org"])
    ts_id = None
    for t in (TeamspaceApi().list_teamspaces(org_id) or []):
        if t.name == cfg["teamspace"]:
            ts_id = t.id
    print(f"[{tag}] org_id={org_id} ts_id={ts_id}")

    st = StudioApi().find_studio(cfg["studio"], ts_id)
    sid = st.id
    print(f"[{tag}] studio_id={sid} workspace_state={st.state}")

    # status
    rr = requests.get(f"{BASE}/v1/projects/{ts_id}/cloudspaces/{sid}/status", headers=H, timeout=30)
    print(f"[{tag}] GET status -> {rr.status_code} {rr.text[:300]}")

    # the actual start call, raw
    body = {"computeConfig": {"name": "cpu", "spot": False}}
    rr = requests.post(f"{BASE}/v1/projects/{ts_id}/cloudspaces/{sid}/start",
                       headers={**H, "Content-Type": "application/json"}, json=body, timeout=60)
    print(f"[{tag}] POST start -> {rr.status_code}")
    print(f"[{tag}] start body = {rr.text[:600]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "A"))
