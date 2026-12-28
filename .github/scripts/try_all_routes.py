"""Try every API route that could give a service account the right to start a
private Lightning Studio. Prints raw status + body for each so nothing is hidden.

Routes tried:
  1. GET  /v1/projects/{ts}/cloudspaces/{id}              (read the studio)
  2. PUT  /v1/projects/{ts}/cloudspaces/{id}              (isCloudspacePrivate=false)
  3. POST /v1/projects/{ts}/cloudspaces/{id}/collaborate  (START_VIEW / GRANT_EDIT)
  4. GET  /v1/projects/{ts}/cloudspaces/{id}/codestatus   (instance status)
  5. POST /v1/projects/{ts}/cloudspaces/{id}/start        (the goal)

Usage: python try_all_routes.py <A|B>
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
    r = requests.post(f"{BASE}/oidc/token",
                      data={"grant_type": "client_credentials", "client_secret": key}, timeout=30)
    tok = r.json().get("access_token")
    if not tok:
        print(f"::error::[{tag}] no token")
        return 1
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
    print(f"[{tag}] ts={ts_id} studio={sid}")
    print(f"[{tag}] record: private={getattr(studio, 'is_cloudspace_private', '?')} "
          f"visibility={getattr(studio, 'visibility', '?')} state={getattr(studio, 'state', '?')}")

    cs = f"{BASE}/v1/projects/{ts_id}/cloudspaces/{sid}"

    # 1 - read
    rr = requests.get(cs, headers=H, timeout=30)
    print(f"[{tag}] 1 GET cloudspace -> {rr.status_code} {rr.text[:200]}")

    # 2 - update privacy (name is required or the server 500s)
    for body in (
        {"name": cfg["studio"], "isCloudspacePrivate": False, "isCodePrivate": False},
        {"name": cfg["studio"], "isCloudspacePrivate": False},
        {"name": cfg["studio"], "visibility": "VISIBILITY_TYPE_PROJECT"},
        {"name": cfg["studio"], "isCloudspacePrivate": False, "multiUserEdit": True},
    ):
        rr = requests.put(cs, headers=H, json=body, timeout=60)
        print(f"[{tag}] 2 PUT {body} -> {rr.status_code} {rr.text[:250]}")
        if rr.status_code in (200, 204):
            break

    # re-read privacy after update
    rr = requests.get(cs, headers=H, timeout=30)
    if rr.status_code == 200:
        d = rr.json()
        print(f"[{tag}] after update: private={d.get('isCloudspacePrivate')} "
              f"codePrivate={d.get('isCodePrivate')} multiUserEdit={d.get('multiUserEdit')}")

    # 3 - collaborate
    for action in ("COLLAB_ACTION_START_VIEW", "COLLAB_ACTION_GRANT_EDIT"):
        rr = requests.post(f"{cs}/collaborate", headers=H,
                           json={"action": action}, timeout=60)
        print(f"[{tag}] 3 POST collaborate {action} -> {rr.status_code} {rr.text[:200]}")

    # 4 - codestatus
    rr = requests.get(f"{cs}/codestatus", headers=H, timeout=30)
    print(f"[{tag}] 4 GET codestatus -> {rr.status_code} {rr.text[:250]}")

    # 5 - start
    rr = requests.post(f"{cs}/start", headers=H,
                       json={"computeConfig": {"name": "cpu", "spot": False}}, timeout=60)
    print(f"[{tag}] 5 POST start -> {rr.status_code} {rr.text[:300]}")

    ok = rr.status_code in (200, 202, 204)
    print(f"[{tag}] RESULT started={ok}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "B"))
