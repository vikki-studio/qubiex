"""Wake Lightning Studios. Entry format: org/teamspace/studio or teamspace/studio or studio."""
import os, sys, traceback

# Baked-in defaults so only the API key + username secrets are needed.
DEFAULTS = {
    "A": "ghost-code-org/default-project/scratch-studio-devbox",
    "B": "qubiex-hub/general/vikashraoa2343-devbox",
}


def parse(entry):
    parts = [p for p in entry.strip().strip("/").split("/") if p]
    if len(parts) >= 3:
        return parts[0], parts[1], parts[2]
    if len(parts) == 2:
        return None, parts[0], parts[1]
    if len(parts) == 1:
        return None, None, parts[0]
    raise ValueError(f"cannot parse studio entry: {entry!r}")


def open_studio(Studio, org, teamspace, name):
    """Open without creating. Signature differs across SDK versions, so try in order."""
    attempts = []
    if org:
        attempts.append({"org": org, "teamspace": teamspace, "create_ok": False})
        attempts.append({"org": org, "teamspace": teamspace})
        attempts.append({"teamspace": f"{org}/{teamspace}", "create_ok": False})
        attempts.append({"teamspace": f"{org}/{teamspace}"})
    elif teamspace:
        attempts.append({"teamspace": teamspace, "create_ok": False})
        attempts.append({"teamspace": teamspace})
    attempts.append({"create_ok": False})
    attempts.append({})

    last = None
    for kw in attempts:
        try:
            return Studio(name, **kw), kw
        except TypeError as e:
            last = e          # unsupported kwarg for this SDK version — try next
            continue
    raise last if last else RuntimeError("could not open studio")


def main(tag):
    from lightning_sdk import Studio
    try:
        import importlib.metadata as md
        print(f"lightning-sdk version: {md.version('lightning-sdk')}")
    except Exception:
        pass

    api_key = os.environ.get("LIGHTNING_API_KEY", "").strip()
    user = os.environ.get("LIGHTNING_USERNAME", "").strip()
    raw = os.environ.get("STUDIO_NAMES", "").strip() or DEFAULTS.get(tag, "")

    if not api_key or not user:
        print(f"::error::LIGHTNING_API_KEY_{tag} / LIGHTNING_USERNAME_{tag} secret missing")
        return 1
    if not raw:
        print(f"::error::STUDIO_NAMES_{tag} variable is empty and no default for tag {tag}")
        return 1

    failed = []
    for entry in [e for e in raw.split(",") if e.strip()]:
        try:
            org, teamspace, name = parse(entry)
            studio, used = open_studio(Studio, org, teamspace, name)
            status = str(studio.status)
            print(f"[{tag}] {entry} status={status} (opened with {used or 'defaults'})")
            low = status.lower()
            if "running" in low and "pending" not in low:
                print(f"[{tag}] {name} already running")
                continue
            studio.start()
            print(f"[{tag}] {name} start() called -> {studio.status}")
        except Exception as e:
            print(f"::error::[{tag}] {entry} failed: {type(e).__name__}: {e}")
            traceback.print_exc()
            failed.append(entry)

    if failed:
        print(f"::error::[{tag}] could not wake: {', '.join(failed)}")
        return 1
    print(f"[{tag}] all studios handled")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "A"))
