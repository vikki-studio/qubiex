import os, sys, traceback

def main(tag):
    from lightning_sdk import Studio
    api_key = os.environ.get("LIGHTNING_API_KEY", "").strip()
    user = os.environ.get("LIGHTNING_USERNAME", "").strip()
    names = [n.strip() for n in os.environ.get("STUDIO_NAMES", "").split(",") if n.strip()]
    if not api_key or not user:
        print(f"::error::LIGHTNING_API_KEY_{tag} / LIGHTNING_USERNAME_{tag} secret missing")
        return 1
    if not names:
        print(f"::error::STUDIO_NAMES_{tag} variable is empty")
        return 1
    failed = []
    for name in names:
        try:
            studio = Studio(name, user=user, create_ok=False)
            status = str(studio.status)
            print(f"[{tag}:{name}] status={status}")
            if "Running" in status:
                print(f"[{tag}:{name}] already running")
                continue
            studio.start()
            print(f"[{tag}:{name}] started -> {studio.status}")
        except Exception as e:
            print(f"::error::[{tag}:{name}] failed: {type(e).__name__}: {e}")
            traceback.print_exc()
            failed.append(name)
    if failed:
        print(f"::error::[{tag}] could not wake: {', '.join(failed)}")
        return 1
    print(f"[{tag}] all studios handled")
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "A"))
