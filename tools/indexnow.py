#!/usr/bin/env python3
"""Pages new or changed since the live site, as an IndexNow request body.

Compares public/sitemap.xml with the deployed one (url + lastmod) and
prints one line of JSON, or nothing when no page changed. Run before deploy.
"""
import json
import re
import sys
import tomllib
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIMIT = 10_000  # IndexNow cap per request


def entries(xml: str) -> dict[str, str]:
    out = {}
    for block in re.findall(r"<url>(.*?)</url>", xml, re.S):
        loc = re.search(r"<loc>(.*?)</loc>", block)
        mod = re.search(r"<lastmod>(.*?)</lastmod>", block)
        if loc:
            out[loc.group(1)] = mod.group(1) if mod else ""
    return out


def main() -> int:
    cfg = tomllib.loads((ROOT / "config.toml").read_text())
    base = cfg["base_url"].rstrip("/")
    key = cfg.get("seo", {}).get("indexnow_key", "")
    if not key:
        return 0
    new = entries((ROOT / "public" / "sitemap.xml").read_text())
    try:
        with urllib.request.urlopen(f"{base}/sitemap.xml", timeout=20) as r:
            old = entries(r.read().decode())
    except Exception as e:  # first deploy or site down: send everything
        print(f"live sitemap unavailable ({e}), sending all pages", file=sys.stderr)
        old = {}
    changed = [u for u, mod in new.items() if old.get(u) != mod][:LIMIT]
    print(f"{len(changed)} changed page(s)", file=sys.stderr)
    if changed:
        host = base.split("://", 1)[1]
        body = {"host": host, "key": key, "keyLocation": f"{base}/{key}.txt", "urlList": changed}
        print(json.dumps(body, ensure_ascii=False, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
