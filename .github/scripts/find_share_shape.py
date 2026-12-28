"""Find the exact request shape that flips a private Lightning Studio to shared.

The plain PUT /cloudspaces/{id} returns 500 "resource name must be specified" —
a gRPC-gateway complaint about body shape, not about permission. Try the nested
shapes plus the side endpoints that can wake a studio.

Usage: python find_share_shape.py <A|B>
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
    print(f"[{tag}] ts={ts_id} sid={sid} private={studio.is_cloudspace_private} codePrivate={studio.is_code_private}")

    cs = f"{BASE}/v1/projects/{ts_id}/cloudspaces/{sid}"
    full = f"projects/{ts_id}/cloudspaces/{sid}"

    shapes = [
        ("nested-lower", {"cloudspace": {"name": name, "isCloudspacePrivate": False, "isCodePrivate": False}}),
        ("nested-camel", {"cloudSpace": {"name": name, "isCloudspacePrivate": False, "isCodePrivate": False}}),
        ("fullres", {"name": full, "isCloudspacePrivate": False, "isCodePrivate": False}),
        ("name+mask", {"name": name, "cloudspace": {"isCloudspacePrivate": False},
                       "updateMask": "isCloudspacePrivate"}),
        ("just-flags", {"isCloudspacePrivate": False}),
    ]
    for label, body in shapes:
        rr = requests.put(cs, headers=H, json=body, timeout=60)
        print(f"[{tag}] PUT[{label}] -> {rr.status_code} {rr.text[:180]}")
        if rr.status_code in (200, 204):
            print(f"[{tag}] *** SUCCESS with {label} ***")
            break

    # side endpoints that can wake a studio
    for path, body in (
        ("/engage", {}),
        ("/ide", {}),
        ("/keep-alive", {}),
        ("/report-stop-at", {"minutes": 240}),
    ):
        try:
            rr = requests.post(cs + path, headers=H, json=body, timeout=45)
            print(f"[{tag}] POST {path} -> {rr.status_code} {rr.text[:180]}")
        except Exception as e:
            print(f"[{tag}] POST {path} -> {type(e).__name__}: {str(e)[:100]}")

    # re-read privacy
    rr = requests.get(cs, headers=H, timeout=30)
    if rr.status_code == 200:
        d = rr.json()
        print(f"[{tag}] now: private={d.get('isCloudspacePrivate')} codePrivate={d.get('isCodePrivate')}")

    rr = requests.post(cs + "/start", headers=H,
                       json={"computeConfig": {"name": "cpu", "spot": False}}, timeout=60)
    print(f"[{tag}] POST start -> {rr.status_code} {rr.text[:250]}")
    return 0 if rr.status_code in (200, 202, 204) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "B"))
