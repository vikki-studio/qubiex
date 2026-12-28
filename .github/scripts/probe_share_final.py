"""Final attempt: find the exact call that turns on team sharing for a studio.

The plain PUT returns 500 "resource name must be specified", which is the IAM
layer asking for a fully-qualified resource name. Try it as a query parameter and
via PATCH, with multiUserEdit (the "allow teamspace members to start" flag).

Usage: python probe_share_final.py <A|B>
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
    name = cfg["studio"]
    print(f"[{tag}] org={org_id} ts={ts_id} sid={sid}")

    cs = f"{BASE}/v1/projects/{ts_id}/cloudspaces/{sid}"
    res_names = [
        f"projects/{ts_id}/cloudspaces/{sid}",
        f"organizations/{org_id}/projects/{ts_id}/cloudspaces/{sid}",
        f"/v1/projects/{ts_id}/cloudspaces/{sid}",
    ]
    body = {"multiUserEdit": True, "isCloudspacePrivate": False, "isCodePrivate": False}

    # A: resource name as query param
    for rn in res_names:
        for qp in ("name", "resourceName", "resource"):
            try:
                rr = requests.put(cs, params={qp: rn}, headers=H, json=body, timeout=60)
                print(f"[{tag}] PUT ?{qp}={rn[:40]} -> {rr.status_code} {rr.text[:160]}")
                if rr.status_code in (200, 204):
                    print(f"[{tag}] *** SUCCESS ***")
                    return finish(tag, H, cs, ts_id, sid)
            except Exception as e:
                print(f"[{tag}] PUT ?{qp} -> {type(e).__name__}")

    # B: PATCH instead of PUT
    for rn in res_names[:1]:
        rr = requests.patch(cs, params={"name": rn}, headers=H, json=body, timeout=60)
        print(f"[{tag}] PATCH ?name -> {rr.status_code} {rr.text[:160]}")

    # C: dedicated sharing endpoint guesses
    for path in ("/share", "/sharing", "/access", "/collaborators"):
        rr = requests.post(cs + path, headers=H, json={"multiUserEdit": True}, timeout=45)
        print(f"[{tag}] POST {path} -> {rr.status_code} {rr.text[:140]}")

    return finish(tag, H, cs, ts_id, sid)


def finish(tag, H, cs, ts_id, sid):
    rr = requests.get(cs, headers=H, timeout=30)
    if rr.status_code == 200:
        d = rr.json()
        print(f"[{tag}] state: private={d.get('isCloudspacePrivate')} "
              f"codePrivate={d.get('isCodePrivate')} multiUserEdit={d.get('multiUserEdit')}")
    rr = requests.post(cs + "/start", headers=H,
                       json={"computeConfig": {"name": "cpu", "spot": False}}, timeout=60)
    print(f"[{tag}] POST start -> {rr.status_code} {rr.text[:220]}")
    return 0 if rr.status_code in (200, 202, 204) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "B"))
