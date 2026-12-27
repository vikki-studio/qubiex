"""Wake / keep alive a Lightning Studio using the low-level SDK API.

Why low-level: Studio(...) in older SDK builds resolves org/teamspace by name and fails
with confusing 403/404s. The API classes expose ids directly and give exact errors.

Usage: python wake_studios.py <A|B>
Env:   LIGHTNING_API_KEY, LIGHTNING_USERNAME (account), optional STUDIO_NAMES override
"""
import os
import sys
import traceback

ACCOUNTS = {
    "A": {"org": "ghost-code-org", "teamspace": "default-project", "studio": "scratch-studio-devbox"},
    "B": {"org": "qubiex-hub",    "teamspace": "general",         "studio": "vikashraoa2343-devbox"},
}


def fail(msg):
    print(f"::error::{msg}")
    return 1


def main(tag):
    from lightning_sdk.api.teamspace_api import AuthApi, TeamspaceApi
    from lightning_sdk.api.org_api import OrgApi
    from lightning_sdk.api.studio_api import StudioApi

    api_key = os.environ.get("LIGHTNING_API_KEY", "").strip()
    username = os.environ.get("LIGHTNING_USERNAME", "").strip()
    if not api_key:
        return fail(f"LIGHTNING_API_KEY_{tag} missing")

    cfg = dict(ACCOUNTS.get(tag) or {})
    if not cfg:
        return fail(f"no config for tag {tag}")

    override = os.environ.get("STUDIO_NAMES", "").strip()
    if override:
        parts = [p for p in override.split("/") if p]
        if len(parts) == 3:
            cfg.update(org=parts[0], teamspace=parts[1], studio=parts[2])

    # ---- 1. who is this key? -------------------------------------------------
    try:
        me = AuthApi().whoami()
        me_name = getattr(getattr(me, "user", None), "name", None) or getattr(me, "username", None)
        print(f"[{tag}] key identity: {me_name!r} (env username was {username!r})")
    except Exception as e:
        print(f"[{tag}] whoami failed: {type(e).__name__}: {e}")

    # ---- 2. resolve org -> teamspace -> studio ids ---------------------------
    org_name, ts_name, studio_name = cfg["org"], cfg["teamspace"], cfg["studio"]
    print(f"[{tag}] target: org={org_name!r} teamspace={ts_name!r} studio={studio_name!r}")

    try:
        org_id = OrgApi().find_org_id(org_name)
    except Exception as e:
        print(f"[{tag}] find_org_id({org_name!r}) -> {type(e).__name__}: {e}")
        org_id = None
    print(f"[{tag}] org_id={org_id}")

    owner_id = org_id
    if not owner_id:
        # Personal teamspaces hang off the user id instead of an org.
        try:
            owner_id = getattr(me, "id", None)
        except Exception:
            owner_id = None
        if not owner_id:
            return fail(f"[{tag}] cannot resolve owner for org {org_name!r}")

    ts_api, st_api = TeamspaceApi(), StudioApi()
    try:
        ts_id = ts_api.find_teamspace_id(ts_name, owner_id)
    except Exception as e:
        print(f"[{tag}] find_teamspace_id -> {type(e).__name__}: {e}")
        ts_id = None
    print(f"[{tag}] teamspace_id={ts_id}")
    if not ts_id:
        try:
            spaces = ts_api.list_teamspaces(owner_id) or []
            print(f"[{tag}] available teamspaces: {[t.name for t in spaces]}")
        except Exception as e:
            print(f"[{tag}] list_teamspaces -> {type(e).__name__}: {e}")
        return fail(f"[{tag}] teamspace {ts_name!r} not found for org {org_name!r}")

    try:
        studio = st_api.find_studio(studio_name, ts_id)
    except Exception as e:
        print(f"[{tag}] find_studio -> {type(e).__name__}: {e}")
        studio = None
    if not studio:
        try:
            names = [s.name for s in (ts_api.list_studios(ts_id) or [])]
            print(f"[{tag}] studios in teamspace: {names}")
        except Exception as e:
            print(f"[{tag}] list_studios -> {type(e).__name__}: {e}")
        return fail(f"[{tag}] studio {studio_name!r} not found")

    studio_id = getattr(studio, "id", None) or getattr(studio, "cluster_id", None)
    state = getattr(studio, "state", None) or getattr(studio, "status", None)
    print(f"[{tag}] studio_id={studio_id} state={state}")

    # ---- 3. keep-alive then start -------------------------------------------
    low = str(state).lower()
    if "running" in low and "pending" not in low and "stopping" not in low:
        print(f"[{tag}] already running")
    else:
        try:
            st_api.start_studio_async(studio_id, ts_id, "cpu")
            print(f"[{tag}] start_studio_async called")
        except Exception as e:
            print(f"[{tag}] start_studio_async -> {type(e).__name__}: {e}")
            traceback.print_exc()
            try:
                st_api.start_studio(studio_id, ts_id, "cpu")
                print(f"[{tag}] start_studio (blocking) returned")
            except Exception as e2:
                return fail(f"[{tag}] start failed: {type(e2).__name__}: {e2}")

    # Keep-alive stops the idle/4h auto-stop where the plan allows it.
    try:
        st_api.start_keeping_alive(ts_id, studio_id)
        print(f"[{tag}] keep-alive enabled")
    except Exception as e:
        print(f"[{tag}] start_keeping_alive unavailable: {type(e).__name__}: {e}")

    try:
        now = st_api.get_studio(studio_name, ts_id)
        print(f"[{tag}] RESULT ok, state={getattr(now,'state',None)}")
    except Exception:
        print(f"[{tag}] RESULT ok (start issued)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "A"))
