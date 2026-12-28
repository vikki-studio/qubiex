"""Give a service account access to a private Lightning Studio by setting its
visibility, then prove the studio actually starts.

Steps: read current visibility -> set VISIBILITY_TYPE_PROJECT -> start -> poll phase.

Usage: python set_visibility_and_start.py <A|B> [--revert]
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

ALIVE = {"CLOUD_SPACE_INSTANCE_STATE_RUNNING", "CLOUD_SPACE_INSTANCE_STATE_PENDING",
         "CLOUD_SPACE_INSTANCE_STATE_IMAGE_BUILDING"}


def token():
    key = (os.environ.get("LIGHTNING_API_KEY") or "").strip()
    if not key.startswith("lit_sa_"):
        raise SystemExit(f"::error::bad key prefix {key[:7]!r}")
    r = requests.post(f"{BASE}/oidc/token",
                      data={"grant_type": "client_credentials", "client_secret": key},
                      timeout=30)
    r.raise_for_status()
    return r.json()["access_token"]


def main(tag):
    revert = "--revert" in sys.argv
    H = {"Authorization": f"Bearer {token()}"}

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
    print(f"[{tag}] ts_id={ts_id} studio_id={sid}")

    vis_url = f"{BASE}/v1/projects/{ts_id}/cloudspaces/{sid}/visibility"

    # 1) read current visibility
    rr = requests.get(vis_url, headers=H, timeout=30)
    print(f"[{tag}] GET visibility -> {rr.status_code} {rr.text[:200]}")

    # 2) set it
    target = "VISIBILITY_TYPE_PROJECT"
    if revert:
        target = "VISIBILITY_TYPE_UNDEFINED"
        print(f"[{tag}] reverting visibility -> {target}")
    else:
        print(f"[{tag}] setting visibility -> {target}")

    for body in ({"visibility": target}, {"visibilityType": target}, {"type": target}):
        rr = requests.put(vis_url, headers={**H, "Content-Type": "application/json"},
                          json=body, timeout=60)
        print(f"[{tag}] PUT visibility {body} -> {rr.status_code} {rr.text[:250]}")
        if rr.status_code in (200, 204):
            break

    if revert:
        return 0

    # 3) re-read to confirm the change stuck
    rr = requests.get(vis_url, headers=H, timeout=30)
    print(f"[{tag}] visibility now -> {rr.status_code} {rr.text[:200]}")

    # 4) start
    start_url = f"{BASE}/v1/projects/{ts_id}/cloudspaces/{sid}/start"
    rr = requests.post(start_url, headers={**H, "Content-Type": "application/json"},
                       json={"computeConfig": {"name": "cpu", "spot": False}}, timeout=60)
    print(f"[{tag}] POST start -> {rr.status_code} {rr.text[:300]}")

    # 5) poll the phase
    st = StudioApi()
    deadline = time.time() + 300
    last = None
    while time.time() < deadline:
        try:
            last = st._get_studio_instance_status(sid, ts_id)
        except Exception as e:
            print(f"[{tag}] status -> {type(e).__name__}: {str(e)[:120]}")
            last = None
        print(f"[{tag}] phase={last}")
        if last in ALIVE:
            break
        time.sleep(20)

    ok = last in ALIVE
    print(f"[{tag}] RESULT phase={last} started={ok}")
    if not ok:
        print(f"::error::[{tag}] studio did not start after visibility change")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "B"))
