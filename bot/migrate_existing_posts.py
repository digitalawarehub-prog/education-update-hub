#!/usr/bin/env python3
"""One-time/idempotent cleanup for previously generated Education Update Hub posts.

- Removes the older inline FAQ block when a page already has the new FAQ section.
- Replaces related-post slug labels with the target page's actual heading/title.
- Leaves post URLs, article facts, dates, and application links unchanged.
"""
from __future__ import annotations

import html
import re
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
POSTS_DIR = ROOT / "generated" / "posts"


def read_title(path: Path) -> str:
    try:
        source = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    patterns = (
        r'<h1\b[^>]*class=["\'][^"\']*(?:ftitle|post-title)[^"\']*["\'][^>]*>(.*?)</h1>',
        r'<title[^>]*>(.*?)</title>',
    )
    for pattern in patterns:
        match = re.search(pattern, source, flags=re.I | re.S)
        if not match:
            continue
        value = re.sub(r"<[^>]+>", " ", match.group(1))
        value = html.unescape(re.sub(r"\s+", " ", value)).strip()
        value = re.sub(r"\s*[|–-]\s*Education Update Hub\s*$", "", value, flags=re.I)
        if value:
            return value
    return ""


def remove_duplicate_inline_faq(source: str) -> tuple[str, bool]:
    # The legacy FAQ is the last .fsec inside the article. The new FAQ section
    # is outside the article and has class="faq-section"; keep that one.
    pattern = re.compile(
        r'<div\b[^>]*class=["\'][^"\']*\bfsec\b[^"\']*["\'][^>]*>\s*'
        r'<h2\b[^>]*>[^<]*(?:अक्सर पूछे जाने वाले प्रश्न|Frequently Asked Questions|FAQ)[^<]*</h2>'
        r'.*?</div>(?=\s*</article>)',
        flags=re.I | re.S,
    )
    updated, count = pattern.subn("", source, count=1)
    return updated, bool(count)


def fix_related_titles(source: str, title_by_name: dict[str, str]) -> tuple[str, int]:
    pattern = re.compile(
        r'(<a\b[^>]*href=["\'][^"\']*/generated/posts/([^"\']+\.html)["\'][^>]*>\s*'
        r'<h3\b[^>]*>)(.*?)(</h3>\s*</a>)',
        flags=re.I | re.S,
    )
    changed = 0

    def replace(match: re.Match[str]) -> str:
        nonlocal changed
        filename = unquote(match.group(2).split("#", 1)[0].split("?", 1)[0])
        filename = Path(filename).name
        title = title_by_name.get(filename, "")
        if not title:
            return match.group(0)
        old = html.unescape(re.sub(r"<[^>]+>", "", match.group(3))).strip()
        if old == title:
            return match.group(0)
        changed += 1
        return match.group(1) + html.escape(title, quote=False) + match.group(4)

    return pattern.sub(replace, source), changed


def main() -> int:
    if not POSTS_DIR.exists():
        print(f"No generated posts folder: {POSTS_DIR}")
        return 0

    posts = sorted(POSTS_DIR.glob("*.html"))
    titles = {p.name: read_title(p) for p in posts}
    faq_fixed = related_fixed = files_changed = 0

    for path in posts:
        try:
            original = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            print(f"SKIP {path.name}: {exc}")
            continue

        updated = original
        if 'class="faq-section"' in updated or "class='faq-section'" in updated:
            updated, removed = remove_duplicate_inline_faq(updated)
            if removed:
                faq_fixed += 1

        updated, rel_count = fix_related_titles(updated, titles)
        related_fixed += rel_count

        if updated != original:
            path.write_text(updated, encoding="utf-8")
            files_changed += 1

    print(
        f"Post migration complete: scanned={len(posts)}, files_changed={files_changed}, "
        f"duplicate_faq_sections_removed={faq_fixed}, related_titles_fixed={related_fixed}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
