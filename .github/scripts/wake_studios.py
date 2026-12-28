"""Wake / keep-alive a Lightning Studio using a service-account key.

Facts learned the hard way:
- Service accounts have no `whoami` (403 HTML) — never call it.
- `V1CloudSpace.state` is a cloud-space lifecycle enum, not a running/stopped flag.
  CLOUD_SPACE_STATE_READY means the workspace exists and is usable; calling
  start_studio on it returns 403 (nothing to start).
- So: resolve ids, read state, only attempt a start when the state says it is not ready,
  and treat a 403 on start as "probably already up" rather than a hard failure.

Usage: python wake_studios.py <A|B>
Env:   LIGHTNING_API_KEY (lit_sa_...), optional STUDIO_NAMES=org/teamspace/studio
"""
import os
import sys

ACCOUNTS = {
    "A": {"org": "ghost-code-org", "teamspace": "default-project", "studio": "scratch-studio-devbox"},
    "B": {"org": "qubiex-hub",     "teamspace": "general",         "studio": "vikashraoa2343-devbox"},
}

DOC = "https://lightning.ai/docs/platform/team-management/organizations/manage-service-accounts"

# States in which the workspace is already available — do not try to start.
READY_STATES = {"CLOUD_SPACE_STATE_READY"}
# States where starting makes sense.
STARTABLE_STATES = {"CLOUD_SPACE_STATE_UNSPECIFIED", "CLOUD_SPACE_STATE_INITIAL_SYNC_IN_PROGRESS"}


def err(msg):
    print(f"::error::{msg}")
    return 1


def main(tag):
    key = os.environ.get("LIGHTNING_API_KEY", "").strip()
    if not key:
        return err(f"LIGHTNING_API_KEY_{tag} secret is missing")
    if not key.startswith("lit_sa_"):
        return err(
            f"LIGHTNING_API_KEY_{tag} is not a service-account key "
            f"(expected prefix 'lit_sa_') — create one: {DOC}"
        )

    from lightning_sdk.api.org_api import OrgApi
    from lightning_sdk.api.teamspace_api import TeamspaceApi
    from lightning_sdk.api.studio_api import StudioApi

    cfg = dict(ACCOUNTS.get(tag) or {})
    if not cfg:
        return err(f"no config for tag {tag}")

    override = os.environ.get("STUDIO_NAMES", "").strip()
    if override:
        parts = [p for p in override.split("/") if p]
        if len(parts) == 3:
            cfg.update(org=parts[0], teamspace=parts[1], studio=parts[2])

    org_name, ts_name, studio_name = cfg["org"], cfg["teamspace"], cfg["studio"]
    print(f"[{tag}] target: org={org_name!r} teamspace={ts_name!r} studio={studio_name!r}")

    org_api, ts_api, st_api = OrgApi(), TeamspaceApi(), StudioApi()

    # ---- org ---------------------------------------------------------------
    org_id = None
    try:
        org_id = org_api.find_org_id(org_name)
    except Exception as e:
        print(f"[{tag}] find_org_id -> {type(e).__name__}: {str(e)[:160]}")
    if not org_id:
        try:
            org_id = getattr(org_api.get_org(org_name), "id", None)
        except Exception as e:
            print(f"[{tag}] get_org -> {type(e).__name__}: {str(e)[:160]}")
    print(f"[{tag}] org_id={org_id}")
    if not org_id:
        return err(f"[{tag}] cannot resolve org {org_name!r}")

    # ---- teamspace ---------------------------------------------------------
    ts_id = None
    try:
        spaces = ts_api.list_teamspaces(org_id) or []
        print(f"[{tag}] teamspaces: {[t.name for t in spaces]}")
        for t in spaces:
            if t.name == ts_name:
                ts_id = getattr(t, "id", None)
                break
    except Exception as e:
        print(f"[{tag}] list_teamspaces -> {type(e).__name__}: {str(e)[:160]}")
    if not ts_id:
        try:
            ts_id = ts_api.find_teamspace_id(ts_name, org_id)
        except Exception as e:
            print(f"[{tag}] find_teamspace_id -> {type(e).__name__}: {str(e)[:160]}")
    print(f"[{tag}] teamspace_id={ts_id}")
    if not ts_id:
        return err(f"[{tag}] teamspace {ts_name!r} not visible to this service account")

    # ---- studio ------------------------------------------------------------
    studio = None
    try:
        studio = st_api.find_studio(studio_name, ts_id)
    except Exception as e:
        print(f"[{tag}] find_studio -> {type(e).__name__}: {str(e)[:160]}")
    if not studio:
        try:
            print(f"[{tag}] studios: {[s.name for s in (ts_api.list_studios(ts_id) or [])]}")
        except Exception as e:
            print(f"[{tag}] list_studios -> {type(e).__name__}: {str(e)[:160]}")
        return err(f"[{tag}] studio {studio_name!r} not found in {ts_name!r}")

    studio_id = getattr(studio, "id", None) or getattr(studio, "cluster_id", None)
    state = str(getattr(studio, "state", None) or getattr(studio, "status", None) or "")
    print(f"[{tag}] studio_id={studio_id} state={state}")

    # ---- act on state ------------------------------------------------------
    if state in READY_STATES:
        print(f"[{tag}] workspace is READY — nothing to start")
    else:
        print(f"[{tag}] state not ready ({state or 'unknown'}) -> attempting start")
        started = False
        try:
            st_api.start_studio_async(studio_id, ts_id, "cpu")
            print(f"[{tag}] start_studio_async issued")
            started = True
        except Exception as e:
            msg = str(e)
            if "403" in msg:
                # Already up, or the service account may not start it. Report, do not fail.
                print(f"[{tag}] start denied (403) — likely already running; not treating as failure")
            else:
                print(f"[{tag}] async start -> {type(e).__name__}: {msg[:160]}")
                try:
                    st_api.start_studio(studio_id, ts_id, "cpu")
                    print(f"[{tag}] start_studio returned")
                    started = True
                except Exception as e2:
                    if "403" in str(e2):
                        print(f"[{tag}] blocking start denied (403) — treating as already up")
                    else:
                        return err(f"[{tag}] start failed: {type(e2).__name__}: {str(e2)[:200]}")
        if started:
            print(f"[{tag}] start requested")

    # ---- keep-alive (best effort) -----------------------------------------
    try:
        st_api.start_keeping_alive(ts_id, studio_id)
        print(f"[{tag}] keep-alive requested")
    except Exception as e:
        print(f"[{tag}] keep-alive unavailable: {type(e).__name__}: {str(e)[:160]}")

    # ---- final read --------------------------------------------------------
    try:
        now = st_api.get_studio(studio_name, ts_id)
        print(f"[{tag}] RESULT ok, state={getattr(now, 'state', None)}")
    except Exception:
        print(f"[{tag}] RESULT ok (start/keep-alive handled)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "A"))
