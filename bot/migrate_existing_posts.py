#!/usr/bin/env python3
"""Re-render existing generated post files using the current HTML template.

This migration is intentionally non-destructive:
- It only rewrites generated/posts/*.html files that already exist.
- It uses the repository's current jobs/archive records as the factual source.
- It preserves filenames/URLs and does not invent or change recruitment facts.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOT = ROOT / "bot"
POSTS = ROOT / "generated" / "posts"


def load_records(path: Path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except FileNotFoundError:
        return []
    except Exception as exc:
        print(f"Could not read {path.relative_to(ROOT)}: {exc}")
        return []


def main() -> int:
    import sys
    sys.path.insert(0, str(BOT))
    from html_generator import generate_post, generate_slug

    if not POSTS.exists():
        print("No generated/posts directory; nothing to migrate.")
        return 0

    existing = {p.name for p in POSTS.glob("*.html")}
    records = (
        load_records(ROOT / "database" / "jobs.json")
        + load_records(ROOT / "database" / "archive.json")
    )

    seen = set()
    rewritten = skipped = failed = 0
    for job in records:
        if not isinstance(job, dict) or not job.get("title"):
            skipped += 1
            continue
        slug = generate_slug(str(job.get("title", "")), job)
        filename = f"{slug}.html"
        if filename not in existing or filename in seen:
            skipped += 1
            continue
        seen.add(filename)
        try:
            result = generate_post(dict(job))
            if result and Path(result).name == filename:
                rewritten += 1
            else:
                failed += 1
                print(f"FAILED: {filename} (generator returned unexpected path)")
        except Exception as exc:
            failed += 1
            print(f"FAILED: {filename}: {exc}")

    print(
        f"Post migration complete: existing={len(existing)}, records={len(records)}, "
        f"rewritten={rewritten}, skipped={skipped}, failed={failed}. "
        "Existing post filenames and URLs were preserved."
    )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
