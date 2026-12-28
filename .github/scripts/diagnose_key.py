"""Diagnose a Lightning service-account key without leaking it.

Exchanges LIGHTNING_API_KEY at /oidc/token and prints the status plus the
error code/description the server returns. Never prints the key itself.
"""
import json
import os
import sys

import requests

KEY = (os.environ.get("LIGHTNING_API_KEY") or "").strip()
TAG = sys.argv[1] if len(sys.argv) > 1 else "?"


def main():
    if not KEY:
        print(f"::error::LIGHTNING_API_KEY_{TAG} is empty")
        return 1

    print(f"[{TAG}] key length={len(KEY)} prefix={KEY[:7]!r} "
          f"looks_like_service_account={KEY.startswith('lit_sa_')}")

    url = "https://platform.lightning.ai/oidc/token"
    try:
        r = requests.post(
            url,
            data={"grant_type": "client_credentials", "client_secret": KEY},
            timeout=30,
        )
    except Exception as e:
        print(f"::error::[{TAG}] token request failed: {type(e).__name__}: {e}")
        return 1

    print(f"[{TAG}] /oidc/token -> HTTP {r.status_code}")
    try:
        body = r.json()
    except ValueError:
        print(f"[{TAG}] body (non-json) = {r.text[:200]}")
        return 1

    # Print only the diagnostic fields, never a token.
    for field in ("error", "error_description", "message", "detail"):
        if field in body:
            print(f"[{TAG}] {field} = {body[field]}")
    token = body.get("access_token")
    if token:
        print(f"[{TAG}] got access_token (length={len(token)}) — key exchange OK")
        # Now try whoami with the real token.
        try:
            me = requests.get(
                "https://platform.lightning.ai/v1/auth/whoami",
                headers={"Authorization": f"Bearer {token}"},
                timeout=30,
            )
            print(f"[{TAG}] whoami -> HTTP {me.status_code}")
            if me.status_code == 200:
                d = me.json()
                print(f"[{TAG}] whoami user={d.get('user', {}).get('name') or d.get('username')}")
            else:
                print(f"[{TAG}] whoami body = {me.text[:300]}")
        except Exception as e:
            print(f"[{TAG}] whoami failed: {type(e).__name__}: {e}")
        return 0

    print(f"::error::[{TAG}] no access_token in response — key rejected")
    return 1


if __name__ == "__main__":
    sys.exit(main())
