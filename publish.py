#!/usr/bin/env python3
"""Append a plain-text or Markdown draft to posts.json without manual JSON edits."""

import argparse
import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

ALLOWED_CATEGORIES = {"Journal", "Essays", "Philosophy & Books", "Notes"}


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or "untitled-entry"


def markdown_to_paragraphs(raw: str) -> list[str]:
    """Split text into clean paragraphs and strip basic Markdown markers."""
    normalized = raw.replace("\r\n", "\n").replace("\r", "\n").strip()
    blocks = [b.strip() for b in re.split(r"\n\s*\n+", normalized) if b.strip()]
    paragraphs: list[str] = []

    for block in blocks:
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        cleaned_lines = []
        for line in lines:
            line = re.sub(r"^#{1,6}\s+", "", line)
            line = re.sub(r"^>\s?", "", line)
            line = re.sub(r"(\*\*|__)(.*?)\1", r"\2", line)
            line = re.sub(r"(\*|_)(.*?)\1", r"\2", line)
            line = re.sub(r"`([^`]+)`", r"\1", line)
            line = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", line)
            cleaned_lines.append(line)

        paragraph = " ".join(cleaned_lines).strip()
        if paragraph:
            paragraphs.append(paragraph)

    return paragraphs


def load_posts(path: Path) -> list[dict]:
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(f"{path} must contain a JSON array.")
    return data


def read_draft(file_arg: str | None) -> tuple[str | None, str]:
    if file_arg:
        draft_path = Path(file_arg)
        text = draft_path.read_text(encoding="utf-8")
        lines = text.splitlines()
        title = None
        body = text
        if lines and lines[0].startswith("# "):
            title = lines[0][2:].strip()
            body = "\n".join(lines[1:])
        return title, body

    if not sys.stdin.isatty():
        return None, sys.stdin.read()

    print("Paste your draft, then press Ctrl+D (Linux/macOS) or Ctrl+Z + Enter (Windows):")
    return None, sys.stdin.read()


def main() -> int:
    parser = argparse.ArgumentParser(description="Publish a draft into posts.json")
    parser.add_argument("draft", nargs="?", help="Path to a .txt or .md draft file")
    parser.add_argument("--title", help="Post title")
    parser.add_argument("--category", default="Journal", help="Journal | Essays | Philosophy & Books | Notes")
    parser.add_argument("--date", default=datetime.now().strftime("%Y-%m-%d"), help="YYYY-MM-DD")
    parser.add_argument("--excerpt", help="Short summary (auto-generated if omitted)")
    parser.add_argument("--id", dest="post_id", help="Custom slug ID")
    parser.add_argument("--posts-file", default="posts.json", help="Target JSON file")
    args = parser.parse_args()

    if args.category not in ALLOWED_CATEGORIES:
        print(f"Invalid category '{args.category}'. Choose from: {', '.join(sorted(ALLOWED_CATEGORIES))}", file=sys.stderr)
        return 1

    detected_title, raw_body = read_draft(args.draft)
    title = (args.title or detected_title or "").strip()
    if not title:
        title = input("Title: ").strip()
    if not title:
        print("Title is required.", file=sys.stderr)
        return 1

    paragraphs = markdown_to_paragraphs(raw_body)
    if not paragraphs:
        print("Draft body is empty.", file=sys.stderr)
        return 1

    posts_path = Path(args.posts_file)
    posts = load_posts(posts_path)

    base_id = slugify(args.post_id or title)
    existing_ids = {p.get("id") for p in posts if isinstance(p, dict)}
    post_id = base_id
    counter = 2
    while post_id in existing_ids:
        post_id = f"{base_id}-{counter}"
        counter += 1

    excerpt = (args.excerpt or paragraphs[0]).strip()
    if len(excerpt) > 180:
        excerpt = excerpt[:177].rsplit(" ", 1)[0].rstrip(".,;:") + "..."

    entry = {
        "id": post_id,
        "title": title,
        "date": args.date,
        "category": args.category,
        "excerpt": excerpt,
        "content": paragraphs,
    }

    if posts_path.exists():
        backup_path = posts_path.with_suffix(".json.bak")
        shutil.copy2(posts_path, backup_path)

    updated = [entry, *posts]
    temp_path = posts_path.with_suffix(".json.tmp")
    temp_path.write_text(json.dumps(updated, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temp_path.replace(posts_path)

    print(f"Published '{title}' -> {posts_path} (id: {post_id})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())