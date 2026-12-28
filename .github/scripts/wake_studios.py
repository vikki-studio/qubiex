"""Wake / keep-alive a Lightning Studio with a service-account (lit_sa_) key.

Hard-won facts:
- Service accounts have no `whoami` (403 HTML) — never call it.
- `V1CloudSpace.state == CLOUD_SPACE_STATE_READY` only means the workspace record
  exists. It does NOT mean the instance is running. The real running state is
  `StudioApi.get_studio_status(...).in_use.phase`:
      PHASE_UNSPECIFIED / None  -> not running
      PHASE_STARTUP             -> starting
      PHASE_RUNTIME             -> running
      PHASE_SHUTDOWN            -> stopping
- start_studio() only accepts a studio that has no live instance; calling it on a
  live one returns 403, so the phase check must come first.

Usage: python wake_studios.py <A|B>
Env:   LIGHTNING_API_KEY (lit_sa_...), optional STUDIO_NAMES=org/teamspace/studio
"""
import os
import sys
import time

ACCOUNTS = {
    "A": {"org": "ghost-code-org", "teamspace": "default-project", "studio": "scratch-studio-devbox"},
    "B": {"org": "qubiex-hub",     "teamspace": "general",         "studio": "vikashraoa2343-devbox"},
}

DOC = "https://lightning.ai/docs/platform/team-management/organizations/manage-service-accounts"

# Phase values that mean "an instance is alive or coming up".
# The real enum is CLOUD_SPACE_INSTANCE_STATE_* (the PHASE_* names appear in older SDKs).
ALIVE = {
    "CLOUD_SPACE_INSTANCE_STATE_RUNNING",
    "CLOUD_SPACE_INSTANCE_STATE_PENDING",
    "CLOUD_SPACE_INSTANCE_STATE_IMAGE_BUILDING",
    "PHASE_RUNTIME",
    "PHASE_STARTUP",
}
DEAD = {
    "CLOUD_SPACE_INSTANCE_STATE_STOPPED",
    "CLOUD_SPACE_INSTANCE_STATE_STOPPING",
    "CLOUD_SPACE_INSTANCE_STATE_DELETED",
    "CLOUD_SPACE_INSTANCE_STATE_FAILED",
    "PHASE_SHUTDOWN",
    "PHASE_UNSPECIFIED",
}
# how long to wait for a start to reach RUNTIME before giving up (seconds)
START_WAIT = 240


def err(msg):
    print(f"::error::{msg}")
    return 1


def phase_of(st_api, studio_id, ts_id):
    """Return the live instance phase string, or None if nothing is running."""
    try:
        status = st_api.get_studio_status(studio_id, ts_id)
    except Exception as e:
        print(f"  get_studio_status -> {type(e).__name__}: {str(e)[:160]}")
        return "UNKNOWN"
    if status is None:
        return None
    inst = getattr(status, "in_use", None) or getattr(status, "requested", None)
    if inst is not None:
        ph = getattr(inst, "phase", None)
        if ph is not None:
            return str(ph)
    return None


def phase_from_record(studio):
    """Fallback: the studio list/find record carries code_status.in_use.phase."""
    try:
        return str(getattr(getattr(studio.code_status, "in_use", None), "phase", None))
    except Exception:
        return None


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
    print(f"[{tag}] studio_id={studio_id} workspace_state={getattr(studio, 'state', None)}")

    # ---- live phase (the only reliable running signal) ---------------------
    ph = phase_of(st_api, studio_id, ts_id)
    if ph in (None, "UNKNOWN"):
        alt = phase_from_record(studio)
        if alt and alt != "None":
            print(f"[{tag}] status RPC unavailable, record phase={alt}")
            ph = alt
    print(f"[{tag}] instance_phase={ph}")

    if ph in ALIVE:
        print(f"[{tag}] already {ph} — nothing to do")
    elif ph == "UNKNOWN":
        print(f"[{tag}] could not read status; not attempting start (avoids a blind 403)")
    else:
        print(f"[{tag}] not running -> starting")
        try:
            st_api.start_studio(studio_id, ts_id, "cpu", max_runtime=60 * 60 * 4)
            print(f"[{tag}] start_studio returned")
        except Exception as e:
            msg = str(e)
            print(f"[{tag}] start_studio -> {type(e).__name__}: {msg[:300]}")
            # Re-read: a 403 is expected when an instance is already coming up.
            ph2 = phase_of(st_api, studio_id, ts_id)
            print(f"[{tag}] phase after start attempt: {ph2}")
            if ph2 not in ALIVE:
                return err(f"[{tag}] start failed and no instance came up ({msg[:160]})")

        # wait briefly for RUNTIME so the log proves it actually woke
        deadline = time.time() + START_WAIT
        last = None
        while time.time() < deadline:
            last = phase_of(st_api, studio_id, ts_id)
            if last == "PHASE_RUNTIME":
                break
            if last in DEAD:
                time.sleep(5)
                continue
            time.sleep(10)
        print(f"[{tag}] final phase={last}")

    # ---- keep-alive (best effort, extends auto-shutdown) ------------------
    try:
        st_api.start_keeping_alive(ts_id, studio_id)
        print(f"[{tag}] keep-alive requested")
    except Exception as e:
        print(f"[{tag}] keep-alive unavailable: {type(e).__name__}: {str(e)[:160]}")

    final = phase_of(st_api, studio_id, ts_id)
    print(f"[{tag}] RESULT phase={final}")
    return 0 if final in ALIVE else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "A"))
