"""Wake / keep-alive a Lightning Studio via service-account API key.

Root cause of every earlier failure: LIGHTNING_API_KEY must be a **service account key**
(prefix `lit_sa_`), created per organisation under Settings -> Service accounts.
A personal API token is rejected at the /oidc/token exchange, which surfaced as 403 on
whoami and 404/403 on org lookups.

Usage: python wake_studios.py <A|B>
Env:   LIGHTNING_API_KEY (lit_sa_...), optional STUDIO_NAMES=org/teamspace/studio
"""
import os
import sys
import traceback

ACCOUNTS = {
    "A": {"org": "ghost-code-org", "teamspace": "default-project", "studio": "scratch-studio-devbox"},
    "B": {"org": "qubiex-hub",     "teamspace": "general",         "studio": "vikashraoa2343-devbox"},
}

DOC = "https://lightning.ai/docs/platform/team-management/organizations/manage-service-accounts"


def err(msg):
    print(f"::error::{msg}")
    return 1


def main(tag):
    key = os.environ.get("LIGHTNING_API_KEY", "").strip()
    if not key:
        return err(f"LIGHTNING_API_KEY_{tag} secret is missing")

    # Fail fast with an actionable message instead of a confusing 403 downstream.
    if not key.startswith("lit_sa_"):
        print(f"::error::LIGHTNING_API_KEY_{tag} is not a service-account key "
              f"(expected it to start with 'lit_sa_', got '{key[:7]}...'). "
              f"Create one at: {DOC}")
        return 1

    from lightning_sdk.api.teamspace_api import AuthApi, TeamspaceApi
    from lightning_sdk.api.org_api import OrgApi
    from lightning_sdk.api.studio_api import StudioApi

    cfg = dict(ACCOUNTS.get(tag) or {})
    if not cfg:
        return err(f"no config for tag {tag}")

    override = os.environ.get("STUDIO_NAMES", "").strip()
    if override:
        parts = [p for p in override.split("/") if p]
        if len(parts) == 3:
            cfg.update(org=parts[0], teamspace=parts[1], studio=parts[2])

    # --- 1. which account does this key act as? --------------------------------
    try:
        me = AuthApi().whoami()
        me_name = (getattr(getattr(me, "user", None), "name", None)
                   or getattr(me, "username", None) or "?")
        me_id = getattr(me, "id", None)
        orgs = getattr(me, "organizations", None) or getattr(me, "orgs", None) or []
        print(f"[{tag}] key acts as: {me_name!r} id={me_id} orgs={orgs}")
    except Exception as e:
        print(f"[{tag}] whoami failed: {type(e).__name__}: {e}")
        traceback.print_exc()
        return err(f"auth failed for account {tag} — check the service-account key")

    # --- 2. resolve org -> teamspace -> studio --------------------------------
    org_name, ts_name, studio_name = cfg["org"], cfg["teamspace"], cfg["studio"]
    print(f"[{tag}] target: org={org_name!r} teamspace={ts_name!r} studio={studio_name!r}")

    org_api, ts_api, st_api = OrgApi(), TeamspaceApi(), StudioApi()

    try:
        org_id = org_api.find_org_id(org_name)
    except Exception as e:
        print(f"[{tag}] find_org_id({org_name!r}) -> {type(e).__name__}: {e}")
        org_id = None
    print(f"[{tag}] org_id={org_id}")

    try:
        spaces = ts_api.list_teamspaces(org_id) or [] if org_id else []
        print(f"[{tag}] teamspaces under org: {[t.name for t in spaces]}")
    except Exception as e:
        print(f"[{tag}] list_teamspaces -> {type(e).__name__}: {e}")

    owner_id = org_id or me_id
    try:
        ts_id = ts_api.find_teamspace_id(ts_name, owner_id)
    except Exception as e:
        print(f"[{tag}] find_teamspace_id -> {type(e).__name__}: {e}")
        ts_id = None
    print(f"[{tag}] teamspace_id={ts_id}")
    if not ts_id:
        return err(f"[{tag}] teamspace {ts_name!r} not found — add the service account to it")

    try:
        studio = st_api.find_studio(studio_name, ts_id)
    except Exception as e:
        print(f"[{tag}] find_studio -> {type(e).__name__}: {e}")
        studio = None
    if not studio:
        try:
            print(f"[{tag}] studios available: {[s.name for s in (ts_api.list_studios(ts_id) or [])]}")
        except Exception as e:
            print(f"[{tag}] list_studios -> {type(e).__name__}: {e}")
        return err(f"[{tag}] studio {studio_name!r} not found")

    studio_id = getattr(studio, "id", None) or getattr(studio, "cluster_id", None)
    state = getattr(studio, "state", None) or getattr(studio, "status", None)
    print(f"[{tag}] studio_id={studio_id} state={state}")

    # --- 3. start if needed, then keep alive ---------------------------------
    low = str(state).lower()
    running = "running" in low and "pending" not in low and "stopping" not in low

    if running:
        print(f"[{tag}] already running")
    else:
        try:
            st_api.start_studio_async(studio_id, ts_id, "cpu")
            print(f"[{tag}] start_studio_async called")
        except Exception as e:
            print(f"[{tag}] async start failed ({type(e).__name__}: {e}); trying blocking start")
            try:
                st_api.start_studio(studio_id, ts_id, "cpu")
                print(f"[{tag}] start_studio returned")
            except Exception as e2:
                traceback.print_exc()
                return err(f"[{tag}] start failed: {type(e2).__name__}: {e2}")

    try:
        st_api.start_keeping_alive(ts_id, studio_id)
        print(f"[{tag}] keep-alive enabled")
    except Exception as e:
        print(f"[{tag}] keep-alive not available: {type(e).__name__}: {e}")

    try:
        now = st_api.get_studio(studio_name, ts_id)
        print(f"[{tag}] RESULT ok state={getattr(now, 'state', None)}")
    except Exception:
        print(f"[{tag}] RESULT ok (start issued)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "A"))
