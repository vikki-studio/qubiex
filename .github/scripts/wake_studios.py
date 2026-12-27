"""Wake Lightning Studios.

Config is explicit per account: the Lightning URL is /<org>/<teamspace>/studios/<studio>,
and each account also has a personal username. Resolution strategies are tried in order
because the SDK's org/teamspace arguments behave differently across versions.

Overrides: STUDIO_NAMES="org/teamspace/studio" (comma separated) replaces the defaults.
"""
import os, sys, traceback

ACCOUNTS = {
    "A": {
        "org": "ghost-code-org",
        "teamspace": "default-project",
        "studio": "scratch-studio-devbox",
        "user": "rajkatrina90",
    },
    "B": {
        "org": "qubiex-hub",
        "teamspace": "general",
        "studio": "vikashraoa2343-devbox",
        "user": "vikashroa2343",
    },
}


def strategies(cfg):
    """(org, teamspace, studio) combinations to try, cheapest first."""
    org, ts, name, user = cfg["org"], cfg["teamspace"], cfg["studio"], cfg["user"]
    return [
        ("org+ts",    dict(org=org, teamspace=ts)),
        ("org+ts+nocreate", dict(org=org, teamspace=ts, create_ok=False)),
        ("ts-only",   dict(teamspace=ts)),
        ("ts-nocreate", dict(teamspace=ts, create_ok=False)),
        ("user+ts",   dict(user=user, teamspace=ts)),
        ("user-only", dict(user=user)),
        ("bare",      {}),
    ]


def describe(Studio):
    """Print what the current key can actually see — makes failures self-explanatory."""
    try:
        from lightning_sdk.organization import Organization
        for slug in {c["org"] for c in ACCOUNTS.values()}:
            try:
                o = Organization(slug)
                names = [t.name for t in o.teamspaces]
                print(f"  org {slug!r} OK, teamspaces={names}")
            except Exception as e:
                print(f"  org {slug!r} -> {type(e).__name__}: {e}")
    except Exception as e:
        print(f"  org probe unavailable: {e}")


def main(tag):
    from lightning_sdk import Studio
    try:
        import importlib.metadata as md
        print(f"lightning-sdk {md.version('lightning-sdk')}")
    except Exception:
        pass

    if not os.environ.get("LIGHTNING_API_KEY", "").strip():
        print(f"::error::LIGHTNING_API_KEY_{tag} is missing")
        return 1
    if not os.environ.get("LIGHTNING_USERNAME", "").strip():
        print(f"::error::LIGHTNING_USERNAME_{tag} is missing")
        return 1

    cfg = ACCOUNTS.get(tag)
    if not cfg:
        print(f"::error::no config for tag {tag}")
        return 1

    # Allow an env override: org/teamspace/studio,studio2...
    override = os.environ.get("STUDIO_NAMES", "").strip()
    if override:
        for entry in [e for e in override.split(",") if e.strip()]:
            parts = [p for p in entry.strip().strip("/").split("/") if p]
            if len(parts) == 3:
                cfg = {**cfg, "org": parts[0], "teamspace": parts[1], "studio": parts[2]}

    print(f"[{tag}] target: org={cfg['org']} teamspace={cfg['teamspace']} studio={cfg['studio']} user={cfg['user']}")

    studio = None
    used = None
    errors = []
    for label, kw in strategies(cfg):
        if label.startswith("org") and not cfg.get("org"):
            continue
        try:
            studio = Studio(cfg["studio"], **kw)
            used = label
            print(f"[{tag}] opened with strategy '{label}' -> status={studio.status}")
            break
        except TypeError as e:
            errors.append(f"{label}: TypeError {e}")
            continue          # unsupported kwarg in this SDK version
        except Exception as e:
            errors.append(f"{label}: {type(e).__name__}: {e}")
            continue

    if studio is None:
        print(f"[{tag}] could not open studio. Attempts:")
        for e in errors:
            print(f"    - {e}")
        print(f"[{tag}] what this key can see:")
        describe(Studio)
        print(f"::error::[{tag}] could not open {cfg['studio']}")
        return 1

    status = str(studio.status)
    low = status.lower()
    if "running" in low and "pending" not in low and "stopping" not in low:
        print(f"[{tag}] already running ({status}) — nothing to do")
        print(f"[{tag}] RESULT: already-running")
        return 0

    print(f"[{tag}] status={status} -> calling start(), this can take a few minutes")
    try:
        studio.start()
    except Exception as e:
        print(f"::error::[{tag}] start() failed: {type(e).__name__}: {e}")
        traceback.print_exc()
        return 1

    print(f"[{tag}] start() returned -> status={studio.status}")
    print(f"[{tag}] RESULT: started (strategy={used})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "A"))
