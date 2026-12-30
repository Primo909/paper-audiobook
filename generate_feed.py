#!/usr/bin/env python3
"""Generate feed.xml, index.html, and per-episode chapters.json for Paper Audiobook.

Reads podcast.json and scans episodes/<YYYY_MM_DD_short_paper_name>/ folders,
each containing metadata.json, description.md, figures, and optional local MP3.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any
from urllib.parse import urljoin


def escape_xml(value: str) -> str:
    return html.escape(str(value), quote=True)


def escape_cdata(value: str) -> str:
    return value.replace("]]>", "]]]]><![CDATA[>")


def format_hms(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def format_psc_time(seconds: float) -> str:
    total_ms = max(0, int(round(seconds * 1000)))
    hours, rem = divmod(total_ms, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}.{ms:03d}"


def format_short_time(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    if total >= 3600:
        return format_hms(total)
    minutes, secs = divmod(total, 60)
    return f"{minutes:02d}:{secs:02d}"


def format_pct(fraction: float) -> str:
    pct = fraction * 100.0
    if abs(pct - round(pct)) < 0.05:
        return f"{int(round(pct))}%"
    return f"{pct:.1f}%"


def ensure_trailing_slash(url: str) -> str:
    return url if url.endswith("/") else url + "/"


def probe_mp3(mp3_path: Path) -> tuple[int, float, list[dict[str, Any]]]:
    """Return (byte_size, duration_seconds, embedded_chapters) for a local audio file."""
    if not mp3_path.is_file():
        raise FileNotFoundError(f"Audio file not found: {mp3_path}")

    byte_size = mp3_path.stat().st_size
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-show_chapters",
        "-print_format",
        "json",
        str(mp3_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    data = json.loads(result.stdout)

    duration_raw = data.get("format", {}).get("duration")
    if duration_raw is None:
        raise ValueError(f"Could not determine duration for {mp3_path}")
    duration_seconds = float(duration_raw)

    embedded: list[dict[str, Any]] = []
    for ch in data.get("chapters", []):
        tags = ch.get("tags") or {}
        title = tags.get("title") or tags.get("TITLE") or f"Chapter {len(embedded) + 1}"
        embedded.append(
            {
                "title": str(title).strip(),
                "start_time": float(ch["start_time"]),
                "description": "",
            }
        )
    return byte_size, duration_seconds, embedded


def render_inline_markdown(text: str) -> str:
    """Minimal inline Markdown renderer (escapes HTML outside links/code)."""
    placeholders: list[str] = []

    def stash(snippet: str) -> str:
        idx = len(placeholders)
        placeholders.append(snippet)
        return f"\x00PH{idx}\x00"

    text = re.sub(
        r"`([^`]+)`",
        lambda m: stash(f"<code>{html.escape(m.group(1))}</code>"),
        text,
    )
    text = re.sub(
        r"!\[([^\]]*)\]\(([^)]+)\)",
        lambda m: stash(
            f'<img src="{html.escape(m.group(2), quote=True)}" '
            f'alt="{html.escape(m.group(1), quote=True)}" style="max-width:100%;" />'
        ),
        text,
    )
    text = re.sub(
        r"\[([^\]]+)\]\(([^)]+)\)",
        lambda m: stash(
            f'<a href="{html.escape(m.group(2), quote=True)}">{html.escape(m.group(1))}</a>'
        ),
        text,
    )

    escaped = html.escape(text, quote=False)
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"__([^_]+)__", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", escaped)
    escaped = re.sub(r"_([^_]+)_", r"<em>\1</em>", escaped)

    for idx, snippet in enumerate(placeholders):
        escaped = escaped.replace(f"\x00PH{idx}\x00", snippet)
    return escaped


def markdown_to_html(md_text: str) -> str:
    """Convert Markdown to HTML using python-markdown if installed, else stdlib fallback."""
    stripped = md_text.strip()
    if not stripped:
        return ""

    try:
        import markdown  # type: ignore[import-not-found]

        return markdown.markdown(stripped, extensions=["extra"])
    except ImportError:
        pass

    blocks = re.split(r"\n\s*\n", stripped)
    rendered: list[str] = []

    for block in blocks:
        lines = [line.rstrip() for line in block.splitlines()]
        first = lines[0].lstrip()

        if first.startswith("<") and re.match(r"^<([a-zA-Z][a-zA-Z0-9]*)\b", first):
            rendered.append("\n".join(lines))
            continue

        heading_match = re.match(r"^(#{1,6})\s+(.*)$", lines[0])
        if heading_match and len(lines) == 1:
            level = len(heading_match.group(1))
            rendered.append(
                f"<h{level}>{render_inline_markdown(heading_match.group(2).strip())}</h{level}>"
            )
            continue

        if all(re.match(r"^\s*[-*+]\s+", ln) for ln in lines):
            items = [
                f"<li>{render_inline_markdown(re.sub(r'^\\s*[-*+]\\s+', '', ln))}</li>"
                for ln in lines
            ]
            rendered.append("<ul>\n" + "\n".join(items) + "\n</ul>")
            continue

        if all(re.match(r"^\s*\d+\.\s+", ln) for ln in lines):
            items = [
                f"<li>{render_inline_markdown(re.sub(r'^\\s*\\d+\\.\\s+', '', ln))}</li>"
                for ln in lines
            ]
            rendered.append("<ol>\n" + "\n".join(items) + "\n</ol>")
            continue

        if all(ln.lstrip().startswith(">") for ln in lines):
            inner = " ".join(re.sub(r"^\s*>\s?", "", ln) for ln in lines)
            rendered.append(f"<blockquote><p>{render_inline_markdown(inner)}</p></blockquote>")
            continue

        paragraph = " ".join(ln.strip() for ln in lines)
        rendered.append(f"<p>{render_inline_markdown(paragraph)}</p>")

    return "\n".join(rendered)


def resolve_chapters(
    episode: dict[str, Any],
    duration_seconds: float,
    embedded_chapters: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    audio_cfg = episode.get("audio", {})
    source = audio_cfg.get("chapters_source", "auto")
    meta_chapters = episode.get("chapters", [])
    desc_by_title = {
        str(c.get("title", "")).strip().lower(): c.get("description", "")
        for c in meta_chapters
    }

    raw: list[dict[str, Any]] = []
    if source == "mp3" or (source == "auto" and embedded_chapters):
        for ch in embedded_chapters:
            title = ch["title"]
            raw.append(
                {
                    "title": title,
                    "start_time": float(ch["start_time"]),
                    "description": desc_by_title.get(title.lower(), ""),
                }
            )
    else:
        for ch in meta_chapters:
            if "start_time" in ch and ch["start_time"] is not None:
                start_time = float(ch["start_time"])
            elif "start_pct" in ch and ch["start_pct"] is not None:
                start_time = float(ch["start_pct"]) * duration_seconds
            else:
                raise ValueError(f"Chapter {ch!r} needs either 'start_time' or 'start_pct'")
            raw.append(
                {
                    "title": str(ch["title"]),
                    "start_time": start_time,
                    "start_pct": ch.get("start_pct"),
                    "description": str(ch.get("description", "")),
                }
            )

    raw.sort(key=lambda c: c["start_time"])

    resolved: list[dict[str, Any]] = []
    for idx, ch in enumerate(raw):
        start_time = ch["start_time"]
        start_pct = (
            float(ch["start_pct"])
            if ch.get("start_pct") is not None
            else (start_time / duration_seconds if duration_seconds > 0 else 0.0)
        )
        if idx + 1 < len(raw):
            next_pct = (
                float(raw[idx + 1]["start_pct"])
                if raw[idx + 1].get("start_pct") is not None
                else (raw[idx + 1]["start_time"] / duration_seconds if duration_seconds > 0 else 1.0)
            )
        else:
            next_pct = 1.0

        clean_start: int | float = (
            int(round(start_time))
            if abs(start_time - round(start_time)) < 0.001
            else round(start_time, 3)
        )
        resolved.append(
            {
                "title": ch["title"],
                "start_time": clean_start,
                "start_pct": start_pct,
                "range_label": f"{format_pct(start_pct)}–{format_pct(next_pct)}",
                "description": ch.get("description", ""),
            }
        )

    return resolved


def build_chapters_json(chapters: list[dict[str, Any]]) -> str:
    payload = {
        "version": "1.2.0",
        "chapters": [
            {"startTime": ch["start_time"], "title": ch["title"]}
            for ch in chapters
        ],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def build_rss_description(
    site: dict[str, Any],
    episode: dict[str, Any],
    episode_base_url: str,
    description_html: str,
    chapters: list[dict[str, Any]],
) -> str:
    site_base_url = ensure_trailing_slash(site["base_url"])
    authors_str = ", ".join(episode.get("authors", []))
    source_links: list[str] = []
    if episode.get("arxiv_html_url"):
        source_links.append(
            f'<a href="{html.escape(episode["arxiv_html_url"], quote=True)}">'
            f'arXiv:{html.escape(episode["arxiv_id"])} (HTML)</a>'
        )
    if episode.get("arxiv_abs_url"):
        source_links.append(
            f'<a href="{html.escape(episode["arxiv_abs_url"], quote=True)}">Abstract</a>'
        )

    parts: list[str] = []
    if authors_str:
        parts.append(f"        <p><strong>Authors:</strong> {html.escape(authors_str)}</p>")
    if source_links:
        parts.append(f"        <p><strong>Source:</strong> {' | '.join(source_links)}</p>")

    if description_html:
        parts.append("")
        parts.append("        <h3>Summary</h3>")
        for line in description_html.splitlines():
            parts.append(f"        {line}")

    if chapters:
        pct_list = " / ".join(format_pct(ch["start_pct"]) for ch in chapters)
        chapter_heading = f"Chapters ({pct_list})" if len(chapters) > 1 else "Chapters"
        parts.append("")
        parts.append(f"        <h3>{html.escape(chapter_heading)}</h3>")
        parts.append("        <ul>")
        for ch in chapters:
            desc = f" — {html.escape(ch['description'])}" if ch["description"] else ""
            parts.append(
                f"          <li><strong>{format_short_time(ch['start_time'])} "
                f"({format_pct(ch['start_pct'])}):</strong> "
                f"{html.escape(ch['title'])}{desc}</li>"
            )
        parts.append("        </ul>")

    figures = episode.get("figures", [])
    if figures:
        parts.append("")
        parts.append("        <h3>Figures</h3>")
        for idx, fig in enumerate(figures):
            src = fig["src"]
            abs_src = src if src.startswith(("http://", "https://")) else urljoin(episode_base_url, src)
            alt = fig.get("alt") or f"Figure {idx + 1}"
            caption = fig.get("caption_html") or ""
            if idx > 0:
                parts.append("")
            parts.append(
                f'        <p><img src="{html.escape(abs_src, quote=True)}" '
                f'alt="{html.escape(alt, quote=True)}" style="max-width:100%;" /></p>'
            )
            if caption:
                parts.append(f"        <p>{caption}</p>")

    table1 = episode.get("table1")
    if table1 and table1.get("rss_highlight_rows"):
        parts.append("")
        parts.append(f"        <h3>{html.escape(table1.get('title', 'Table 1 Summary'))}</h3>")
        if table1.get("caption_html"):
            parts.append(f"        <p>{table1['caption_html']}</p>")
        parts.append("        <ul>")
        rows = table1.get("rows", [])
        for row_idx in table1["rss_highlight_rows"]:
            if 0 <= row_idx < len(rows):
                r = rows[row_idx]
                parts.append(
                    f"          <li><strong>{html.escape(r['domain'])}:</strong> "
                    f"N={html.escape(r['N'])}, K={html.escape(r['K'])}, "
                    f"1-step={html.escape(r['one_step'])}&times;10<sup>&minus;9</sup>, "
                    f"Rollout={html.escape(r['rollout'])}&times;10<sup>&minus;3</sup></li>"
                )
        parts.append("        </ul>")

    parts.append("")
    parts.append(
        f'        <p><a href="{html.escape(site_base_url, quote=True)}">'
        "Paper Audiobook feed &amp; subscription page</a></p>"
    )
    return "\n" + "\n".join(parts) + "\n      "


def build_item_xml(
    site: dict[str, Any],
    episode_dir: Path,
    episode_rel_url: str,
) -> tuple[str, dict[str, Any]]:
    meta_path = episode_dir / "metadata.json"
    desc_path = episode_dir / "description.md"
    episode = json.loads(meta_path.read_text(encoding="utf-8"))
    description_md = desc_path.read_text(encoding="utf-8") if desc_path.is_file() else ""
    description_html = markdown_to_html(description_md)

    episode_base_url = ensure_trailing_slash(episode_rel_url)
    audio_cfg = episode.get("audio", {})
    local_mp3: Path | None = (
        episode_dir / audio_cfg["local_path"] if audio_cfg.get("local_path") else None
    )

    embedded_chapters: list[dict[str, Any]] = []
    if local_mp3 is not None:
        audio_length, duration_seconds, embedded_chapters = probe_mp3(local_mp3)
        rel_audio = Path(audio_cfg["local_path"]).as_posix().lstrip("./")
        audio_url = (
            audio_cfg["url"]
            if audio_cfg.get("url") and not audio_cfg.get("placeholder")
            else urljoin(episode_base_url, rel_audio)
        )
        is_placeholder = False
    else:
        audio_url = audio_cfg["url"]
        audio_length = int(audio_cfg["length_bytes"])
        duration_seconds = float(audio_cfg["duration_seconds"])
        is_placeholder = bool(audio_cfg.get("placeholder", False))

    audio_mime = audio_cfg.get("mime_type", "audio/mpeg")
    chapters_filename = episode.get("chapters_file", "chapters.json")
    chapters_url = urljoin(episode_base_url, chapters_filename)
    chapters = resolve_chapters(episode, duration_seconds, embedded_chapters)

    chapters_json = build_chapters_json(chapters)
    json.loads(chapters_json)
    (episode_dir / chapters_filename).write_text(chapters_json, encoding="utf-8")

    arxiv_id = episode.get("arxiv_id", "")
    item_title = episode.get("feed_title") or (
        f"{episode['title']} (arXiv:{arxiv_id})" if arxiv_id else episode["title"]
    )
    psc_lines = "\n".join(
        f'        <psc:chapter start="{format_psc_time(ch["start_time"])}" '
        f'title="{escape_xml(ch["title"])} ({escape_xml(ch["range_label"])})" />'
        for ch in chapters
    )
    rss_description_html = build_rss_description(
        site=site,
        episode=episode,
        episode_base_url=episode_base_url,
        description_html=description_html,
        chapters=chapters,
    )

    audio_comment = (
        "      <!-- Placeholder MP3 hosted on Archive.org -->"
        if is_placeholder
        else "      <!-- Episode audio MP3 -->"
    )
    duration_comment = (
        f"      <!-- Illustrative {format_short_time(duration_seconds)} duration -->"
        if is_placeholder
        else "      <!-- Duration measured from MP3 -->"
    )

    item_xml = f"""    <item>
      <title>{escape_xml(item_title)}</title>
      <guid isPermaLink="false">{escape_xml(episode["guid"])}</guid>
      <pubDate>{escape_xml(episode["pub_date"])}</pubDate>
      <link>{escape_xml(ensure_trailing_slash(site["base_url"]))}</link>

{audio_comment}
      <enclosure
        url="{escape_xml(audio_url)}"
        length="{audio_length}"
        type="{escape_xml(audio_mime)}"/>

{duration_comment}
      <itunes:duration>{format_hms(duration_seconds)}</itunes:duration>

      <!-- Podcasting 2.0 external chapters -->
      <podcast:chapters
        url="{escape_xml(chapters_url)}"
        type="application/json+chapters"/>

      <!-- Podlove Simple Chapters (supported natively by AntennaPod) -->
      <psc:chapters version="1.2">
{psc_lines}
      </psc:chapters>

      <description><![CDATA[{escape_cdata(rss_description_html)}]]></description>
    </item>"""

    summary = {
        "folder": episode_dir.name,
        "duration": format_hms(duration_seconds),
        "bytes": audio_length,
        "chapters": len(chapters),
        "placeholder": is_placeholder,
    }
    return item_xml, summary


def build_feed_xml(site: dict[str, Any], items_xml: list[str]) -> str:
    base_url = ensure_trailing_slash(site["base_url"])
    feed_url = site["feed_url"]
    explicit_str = "true" if site.get("explicit", False) else "false"
    copyright_line = (
        f"    <copyright>{escape_xml(site['copyright'])}</copyright>\n"
        if site.get("copyright")
        else ""
    )

    cover_image = site.get("cover_image")
    cover_xml = ""
    if cover_image:
        cover_url = (
            cover_image
            if cover_image.startswith(("http://", "https://"))
            else urljoin(base_url, cover_image)
        )
        cover_xml = (
            f'\n    <itunes:image href="{escape_xml(cover_url)}"/>\n'
            f"    <image>\n"
            f"      <url>{escape_xml(cover_url)}</url>\n"
            f"      <title>{escape_xml(site['title'])}</title>\n"
            f"      <link>{escape_xml(base_url)}</link>\n"
            f"    </image>\n"
        )

    joined_items = "\n\n".join(items_xml)
    xml_text = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"
     xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd"
     xmlns:atom="http://www.w3.org/2005/Atom"
     xmlns:podcast="https://podcastindex.org/namespace/1.0"
     xmlns:psc="http://podlove.org/simple-chapters">

  <channel>
    <title>{escape_xml(site["title"])}</title>
    <link>{escape_xml(base_url)}</link>
    <description>
      {escape_xml(site["description"])}
    </description>
{copyright_line}    <language>{escape_xml(site.get("language", "en"))}</language>
    <itunes:author>{escape_xml(site.get("author", site["title"]))}</itunes:author>
    <itunes:explicit>{explicit_str}</itunes:explicit>
{cover_xml}
    <atom:link
      href="{escape_xml(feed_url)}"
      rel="self"
      type="application/rss+xml"/>

{joined_items}
  </channel>
</rss>
"""
    ET.fromstring(xml_text)
    return xml_text


def build_index_html(site: dict[str, Any]) -> str:
    feed_url = site["feed_url"]
    subscribe_url = re.sub(r"^https?://", "antennapod-subscribe://", feed_url)
    title = html.escape(site["title"])
    lang = html.escape(site.get("language", "en"), quote=True)
    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
  <meta charset="UTF-8">
  <title>{title}</title>
</head>
<body>
  <h1>{title}</h1>
  <p><a href="feed.xml">RSS Feed (feed.xml)</a></p>
  <p><a href="{html.escape(subscribe_url, quote=True)}">Subscribe in AntennaPod</a></p>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate feed.xml, index.html, and per-episode chapters.json."
    )
    parser.add_argument(
        "--podcast",
        type=Path,
        default=Path("podcast.json"),
        help="Path to podcast.json channel configuration",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("."),
        help="Output directory for feed.xml and index.html",
    )
    args = parser.parse_args()

    site = json.loads(args.podcast.read_text(encoding="utf-8"))
    base_url = ensure_trailing_slash(site["base_url"])
    episodes_dir = Path(site.get("episodes_dir", "episodes"))

    episode_dirs = sorted(
        (d for d in episodes_dir.iterdir() if d.is_dir() and (d / "metadata.json").is_file()),
        key=lambda d: d.name,
        reverse=True,
    )
    if not episode_dirs:
        raise FileNotFoundError(f"No episode folders with metadata.json found in {episodes_dir}")

    items_xml: list[str] = []
    summaries: list[dict[str, Any]] = []
    for ep_dir in episode_dirs:
        ep_url = urljoin(base_url, f"{episodes_dir.as_posix().strip('/')}/{ep_dir.name}/")
        item_xml, summary = build_item_xml(site, ep_dir, ep_url)
        items_xml.append(item_xml)
        summaries.append(summary)

    args.out_dir.mkdir(parents=True, exist_ok=True)

    feed_out = args.out_dir / "feed.xml"
    feed_out.write_text(build_feed_xml(site, items_xml), encoding="utf-8")

    index_out = args.out_dir / "index.html"
    index_out.write_text(build_index_html(site), encoding="utf-8")

    print(f"Generated {feed_out}, {index_out} ({len(summaries)} episode(s)):")
    for s in summaries:
        print(
            f"  - {s['folder']}: duration={s['duration']}, bytes={s['bytes']}, "
            f"chapters={s['chapters']}, placeholder={s['placeholder']}"
        )


if __name__ == "__main__":
    main()
