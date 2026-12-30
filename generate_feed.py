#!/usr/bin/env python3
"""Generate feed.xml, chapters.json, and index.html for Paper Audiobook.

Reads metadata.json + description.md + optional local MP3 (byte size, duration,
and embedded ID3/FFmpeg chapter tags via ffprobe) and outputs:
  - chapters.json  (Podcasting 2.0 v1.2.0 chapters)
  - feed.xml       (RSS 2.0 + iTunes + Podcasting 2.0 + Podlove Simple Chapters)
  - index.html     (static web page with player, chapters, figures, and tables)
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
        start_time = float(ch["start_time"])
        embedded.append(
            {
                "title": str(title).strip(),
                "start_time": start_time,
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

    # Inline code
    text = re.sub(
        r"`([^`]+)`",
        lambda m: stash(f"<code>{html.escape(m.group(1))}</code>"),
        text,
    )
    # Images
    text = re.sub(
        r"!\[([^\]]*)\]\(([^)]+)\)",
        lambda m: stash(
            f'<img src="{html.escape(m.group(2), quote=True)}" '
            f'alt="{html.escape(m.group(1), quote=True)}" style="max-width:100%;" />'
        ),
        text,
    )
    # Links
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

        # Pass through raw HTML blocks untouched
        if first.startswith("<") and re.match(r"^<([a-zA-Z][a-zA-Z0-9]*)\b", first):
            rendered.append("\n".join(lines))
            continue

        # Headings
        heading_match = re.match(r"^(#{1,6})\s+(.*)$", lines[0])
        if heading_match and len(lines) == 1:
            level = len(heading_match.group(1))
            rendered.append(f"<h{level}>{render_inline_markdown(heading_match.group(2).strip())}</h{level}>")
            continue

        # Unordered list
        if all(re.match(r"^\s*[-*+]\s+", ln) for ln in lines):
            items = [
                f"<li>{render_inline_markdown(re.sub(r'^\\s*[-*+]\\s+', '', ln))}</li>"
                for ln in lines
            ]
            rendered.append("<ul>\n" + "\n".join(items) + "\n</ul>")
            continue

        # Ordered list
        if all(re.match(r"^\s*\d+\.\s+", ln) for ln in lines):
            items = [
                f"<li>{render_inline_markdown(re.sub(r'^\\s*\\d+\\.\\s+', '', ln))}</li>"
                for ln in lines
            ]
            rendered.append("<ol>\n" + "\n".join(items) + "\n</ol>")
            continue

        # Blockquote
        if all(ln.lstrip().startswith(">") for ln in lines):
            inner = " ".join(re.sub(r"^\s*>\s?", "", ln) for ln in lines)
            rendered.append(f"<blockquote><p>{render_inline_markdown(inner)}</p></blockquote>")
            continue

        # Paragraph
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

        # Emit clean int when within 1ms of a whole second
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
            {
                "startTime": ch["start_time"],
                "title": ch["title"],
            }
            for ch in chapters
        ],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def build_rss_description(
    site: dict[str, Any],
    episode: dict[str, Any],
    description_html: str,
    chapters: list[dict[str, Any]],
) -> str:
    base_url = site["base_url"]
    if not base_url.endswith("/"):
        base_url += "/"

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
        chapter_heading = "Chapters"
        if all(ch["start_pct"] is not None for ch in chapters) and len(chapters) > 1:
            pct_list = " / ".join(format_pct(ch["start_pct"]) for ch in chapters)
            chapter_heading = f"Chapters ({pct_list})"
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
            abs_src = src if src.startswith(("http://", "https://")) else urljoin(base_url, src)
            alt = fig.get("rss_alt") or fig.get("alt") or f"Figure {idx + 1}"
            caption = fig.get("rss_caption_html") or fig.get("caption_html") or ""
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
        rss_title = table1.get("rss_title") or table1.get("title") or "Table 1 Summary"
        parts.append(f"        <h3>{html.escape(rss_title)}</h3>")
        if table1.get("rss_caption_html"):
            parts.append(f"        <p>{table1['rss_caption_html']}</p>")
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
        f'        <p><a href="{html.escape(base_url, quote=True)}">'
        "View full Table 1, figures, and interactive chapter player</a></p>"
    )

    return "\n" + "\n".join(parts) + "\n      "


def build_feed_xml(
    site: dict[str, Any],
    episode: dict[str, Any],
    audio_url: str,
    audio_length: int,
    audio_mime: str,
    duration_seconds: float,
    chapters_url: str,
    chapters: list[dict[str, Any]],
    rss_description_html: str,
    is_placeholder: bool,
) -> str:
    base_url = site["base_url"]
    feed_url = site["feed_url"]
    arxiv_id = episode.get("arxiv_id", "")
    item_title = episode.get("feed_title") or (
        f"{episode['title']} (arXiv:{arxiv_id})" if arxiv_id else episode["title"]
    )
    explicit_str = "true" if site.get("explicit", False) else "false"
    cover_image = site.get("cover_image")
    cover_url = (
        (cover_image if cover_image.startswith(("http://", "https://")) else urljoin(base_url, cover_image))
        if cover_image
        else None
    )
    cover_xml = ""
    if cover_url:
        cover_xml = (
            f'\n    <itunes:image href="{escape_xml(cover_url)}"/>\n'
            f"    <image>\n"
            f"      <url>{escape_xml(cover_url)}</url>\n"
            f"      <title>{escape_xml(site['title'])}</title>\n"
            f"      <link>{escape_xml(base_url)}</link>\n"
            f"    </image>\n"
        )

    psc_lines = "\n".join(
        f'        <psc:chapter start="{format_psc_time(ch["start_time"])}" '
        f'title="{escape_xml(ch["title"])} ({escape_xml(ch["range_label"])})" />'
        for ch in chapters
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
    <language>{escape_xml(site.get("language", "en"))}</language>
    <itunes:author>{escape_xml(site.get("author", site["title"]))}</itunes:author>
    <itunes:explicit>{explicit_str}</itunes:explicit>
{cover_xml}
    <atom:link
      href="{escape_xml(feed_url)}"
      rel="self"
      type="application/rss+xml"/>

    <item>
      <title>{escape_xml(item_title)}</title>
      <guid isPermaLink="false">{escape_xml(episode["guid"])}</guid>
      <pubDate>{escape_xml(episode["pub_date"])}</pubDate>
      <link>{escape_xml(base_url)}</link>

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
    </item>
  </channel>
</rss>
"""
    # Validate generated XML is well-formed
    ET.fromstring(xml_text)
    return xml_text


def build_index_html(
    site: dict[str, Any],
    episode: dict[str, Any],
    description_html: str,
    audio_src: str,
    audio_mime: str,
    duration_seconds: float,
    chapters: list[dict[str, Any]],
    is_placeholder: bool,
) -> str:
    feed_url = site["feed_url"]
    subscribe_url = re.sub(r"^https?://", "antennapod-subscribe://", feed_url)
    cover_image = site.get("cover_image")
    cover_html = (
        f'    <img class="cover" src="{html.escape(cover_image, quote=True)}" '
        f'alt="{html.escape(site["title"], quote=True)} cover art" />\n'
        if cover_image
        else ""
    )
    arxiv_id = episode.get("arxiv_id", "")
    page_title = f"{site['title']} — arXiv:{arxiv_id}" if arxiv_id else f"{site['title']} — {episode['title']}"

    authors_html = html.escape(", ".join(episode.get("authors", [])))
    meta_parts = [authors_html] if authors_html else []
    if episode.get("arxiv_html_url"):
        meta_parts.append(
            f'<a href="{html.escape(episode["arxiv_html_url"], quote=True)}">'
            f"arXiv:{html.escape(arxiv_id)} (HTML)</a>"
        )
    header_meta = " &middot;\n      ".join(meta_parts)

    audio_note = episode.get("audio", {}).get("note")
    if not is_placeholder and not audio_note:
        size_note = f"Duration: {format_short_time(duration_seconds)}."
        audio_note = f"{size_note} Chapter buttons jump to the exact chapter timestamps."
    elif not is_placeholder and episode.get("audio", {}).get("placeholder"):
        audio_note = f"Duration: {format_short_time(duration_seconds)}. Chapter buttons jump to the exact chapter timestamps."

    chapter_buttons = "\n".join(
        (
            f'      <button type="button" onclick="jumpToPct({ch["start_pct"]:.6g})">'
            f'{html.escape(ch["title"])} ({html.escape(ch["range_label"])})</button>'
            if is_placeholder
            else f'      <button type="button" onclick="jumpToTime({ch["start_time"]})">'
            f'{html.escape(ch["title"])} ({format_short_time(ch["start_time"])})</button>'
        )
        for ch in chapters
    )

    abstract_html = episode.get("abstract_html") or description_html

    figures_html_parts: list[str] = []
    for fig in episode.get("figures", []):
        src = html.escape(fig["src"], quote=True)
        alt = html.escape(fig.get("alt", ""), quote=True)
        caption = fig.get("caption_html", "")
        figures_html_parts.append(
            f"""    <figure>
      <img src="{src}" alt="{alt}" />
      <figcaption>
        {caption}
      </figcaption>
    </figure>"""
        )
    figures_section = ""
    if figures_html_parts:
        figures_section = (
            "\n  <section>\n    <h2>Figures</h2>\n\n"
            + "\n\n".join(figures_html_parts)
            + "\n  </section>\n"
        )

    table1_html = ""
    table1 = episode.get("table1")
    if table1:
        header_cells = []
        for h in table1.get("headers", []):
            cls = ' class="num"' if h.get("numeric") else ""
            header_cells.append(f"          <th{cls}>{h['label_html']}</th>")
        row_lines = []
        for row in table1.get("rows", []):
            tr_cls = ' class="divider"' if row.get("divider") else ""
            row_lines.append(
                f'        <tr{tr_cls}><td>{html.escape(row["domain"])}</td>'
                f'<td class="num">{html.escape(row["N"])}</td>'
                f'<td class="num">{html.escape(row["K"])}</td>'
                f'<td class="num">{html.escape(row["one_step"])}</td>'
                f'<td class="num">{html.escape(row["rollout"])}</td></tr>'
            )
        table1_caption = (
            f'    <p class="meta">{table1["caption_html"]}</p>\n'
            if table1.get("caption_html")
            else ""
        )
        table1_html = f"""    <h3>{html.escape(table1["title"])}</h3>
{table1_caption}    <table>
      <thead>
        <tr>
{chr(10).join(header_cells)}
        </tr>
      </thead>
      <tbody>
{chr(10).join(row_lines)}
      </tbody>
    </table>

"""

    ts_header = (
        f"Timestamp (for {format_short_time(duration_seconds)} track)"
        if is_placeholder
        else "Timestamp"
    )
    chapter_rows = "\n".join(
        f'        <tr><td>{html.escape(ch["title"])}</td>'
        f'<td>{html.escape(ch["range_label"].replace("–", " – "))}</td>'
        f'<td>{format_short_time(ch["start_time"])}</td></tr>'
        for ch in chapters
    )

    fallback_duration_int = int(round(duration_seconds))

    return f"""<!DOCTYPE html>
<html lang="{html.escape(site.get("language", "en"), quote=True)}">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{html.escape(page_title)}</title>
  <style>
    body {{
      font-family: system-ui, -apple-system, sans-serif;
      line-height: 1.6;
      max-width: 860px;
      margin: 2rem auto;
      padding: 0 1rem;
      color: #1f2937;
      background: #f9fafb;
    }}
    header, section {{
      background: #ffffff;
      border: 1px solid #e5e7eb;
      border-radius: 10px;
      padding: 1.5rem;
      margin-bottom: 1.5rem;
    }}
    h1 {{ margin-top: 0; font-size: 1.6rem; }}
    .header-layout {{
      display: flex;
      gap: 1.25rem;
      align-items: center;
    }}
    .cover {{
      width: 112px;
      height: 112px;
      border-radius: 10px;
      object-fit: cover;
      flex-shrink: 0;
      border: 1px solid #e5e7eb;
    }}
    @media (max-width: 600px) {{
      .header-layout {{ flex-direction: column; align-items: flex-start; }}
    }}
    .meta {{ color: #4b5563; font-size: 0.95rem; margin-bottom: 1rem; }}
    .btn {{
      display: inline-block;
      background: #2563eb;
      color: #fff;
      text-decoration: none;
      padding: 0.5rem 1rem;
      border-radius: 6px;
      font-weight: 500;
      margin-right: 0.5rem;
    }}
    .btn-outline {{
      background: transparent;
      color: #2563eb;
      border: 1px solid #2563eb;
    }}
    audio {{ width: 100%; margin: 1rem 0 0.5rem; }}
    .chapters button {{
      margin-right: 0.5rem;
      margin-top: 0.5rem;
      padding: 0.4rem 0.8rem;
      border: 1px solid #d1d5db;
      border-radius: 6px;
      background: #f3f4f6;
      cursor: pointer;
    }}
    .chapters button:hover {{ background: #e5e7eb; }}
    figure {{
      margin: 1.25rem 0;
      padding: 1rem;
      border: 1px solid #e5e7eb;
      border-radius: 8px;
      background: #fafafa;
      text-align: center;
    }}
    figure img {{ max-width: 100%; height: auto; border-radius: 4px; }}
    figcaption {{ margin-top: 0.6rem; font-size: 0.92rem; color: #374151; text-align: left; }}
    table {{
      width: 100%;
      border-collapse: collapse;
      margin: 1rem 0;
      font-size: 0.92rem;
    }}
    th, td {{
      border: 1px solid #d1d5db;
      padding: 0.55rem 0.75rem;
      text-align: left;
    }}
    th {{ background: #f3f4f6; }}
    tr.divider td {{ border-top: 2px solid #9ca3af; }}
    .num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  </style>
</head>
<body>

  <header>
    <div class="header-layout">
{cover_html}      <div>
        <h1>{html.escape(episode["title"])}</h1>
        <p class="meta">
          {header_meta}
        </p>
        <a class="btn" href="feed.xml">RSS Feed (feed.xml)</a>
        <a class="btn btn-outline" href="{html.escape(subscribe_url, quote=True)}">Subscribe in AntennaPod</a>
      </div>
    </div>
  </header>

  <section>
    <h2>Episode Audio &amp; Chapters</h2>
    <p class="meta">{html.escape(audio_note or "")}</p>
    <audio id="player" controls preload="metadata">
      <source src="{html.escape(audio_src, quote=True)}" type="{html.escape(audio_mime, quote=True)}" />
      Your browser does not support the audio element.
    </audio>
    <div class="chapters">
{chapter_buttons}
    </div>
  </section>

  <section>
    <h2>Abstract</h2>
    <p>
      {abstract_html}
    </p>
  </section>
{figures_section}
  <section>
    <h2>Tables</h2>

{table1_html}    <h3>Table 2. Episode Chapters</h3>
    <table>
      <thead>
        <tr>
          <th>Chapter</th>
          <th>Range</th>
          <th>{html.escape(ts_header)}</th>
        </tr>
      </thead>
      <tbody>
{chapter_rows}
      </tbody>
    </table>
  </section>

  <script>
    const player = document.getElementById('player');
    function jumpToTime(seconds) {{
      player.currentTime = seconds;
      player.play();
    }}
    function jumpToPct(pct) {{
      if (player.duration && !isNaN(player.duration)) {{
        player.currentTime = player.duration * pct;
        player.play();
      }} else {{
        // Fallback to configured duration if metadata hasn't loaded yet
        player.currentTime = {fallback_duration_int} * pct;
        player.play();
      }}
    }}
  </script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate feed.xml, chapters.json, and index.html from metadata.json + description.md."
    )
    parser.add_argument("--metadata", type=Path, default=Path("metadata.json"), help="Path to metadata.json")
    parser.add_argument("--description", type=Path, default=Path("description.md"), help="Path to description.md")
    parser.add_argument("--audio", type=Path, default=None, help="Optional local MP3 file path")
    parser.add_argument("--audio-url", type=str, default=None, help="Override enclosure audio URL")
    parser.add_argument("--out-dir", type=Path, default=Path("."), help="Output directory")
    args = parser.parse_args()

    meta = json.loads(args.metadata.read_text(encoding="utf-8"))
    description_md = args.description.read_text(encoding="utf-8") if args.description.is_file() else ""
    description_html = markdown_to_html(description_md)

    site = meta["site"]
    episode = meta["episode"]
    audio_cfg = episode.get("audio", {})
    base_url = site["base_url"] if site["base_url"].endswith("/") else site["base_url"] + "/"

    local_mp3: Path | None = args.audio or (
        Path(audio_cfg["local_path"]) if audio_cfg.get("local_path") else None
    )

    embedded_chapters: list[dict[str, Any]] = []
    if local_mp3 is not None:
        audio_length, duration_seconds, embedded_chapters = probe_mp3(local_mp3)
        rel_path = local_mp3.as_posix().lstrip("./")
        audio_url = args.audio_url or (
            audio_cfg["url"]
            if audio_cfg.get("url") and not audio_cfg.get("placeholder")
            else urljoin(base_url, rel_path)
        )
        audio_src = args.audio_url or rel_path
        is_placeholder = False
    else:
        audio_url = args.audio_url or audio_cfg["url"]
        audio_src = audio_url
        audio_length = int(audio_cfg["length_bytes"])
        duration_seconds = float(audio_cfg["duration_seconds"])
        is_placeholder = bool(audio_cfg.get("placeholder", False))

    audio_mime = audio_cfg.get("mime_type", "audio/mpeg")
    chapters_filename = episode.get("chapters_file", "chapters.json")
    chapters_url = urljoin(base_url, chapters_filename)
    chapters = resolve_chapters(episode, duration_seconds, embedded_chapters)

    args.out_dir.mkdir(parents=True, exist_ok=True)

    chapters_json = build_chapters_json(chapters)
    # Validate generated JSON
    json.loads(chapters_json)
    chapters_out = args.out_dir / chapters_filename
    chapters_out.write_text(chapters_json, encoding="utf-8")

    rss_description_html = build_rss_description(site, episode, description_html, chapters)
    feed_xml = build_feed_xml(
        site=site,
        episode=episode,
        audio_url=audio_url,
        audio_length=audio_length,
        audio_mime=audio_mime,
        duration_seconds=duration_seconds,
        chapters_url=chapters_url,
        chapters=chapters,
        rss_description_html=rss_description_html,
        is_placeholder=is_placeholder,
    )
    feed_out = args.out_dir / "feed.xml"
    feed_out.write_text(feed_xml, encoding="utf-8")

    index_html = build_index_html(
        site=site,
        episode=episode,
        description_html=description_html,
        audio_src=audio_src,
        audio_mime=audio_mime,
        duration_seconds=duration_seconds,
        chapters=chapters,
        is_placeholder=is_placeholder,
    )
    index_out = args.out_dir / "index.html"
    index_out.write_text(index_html, encoding="utf-8")

    print(
        f"Generated {chapters_out}, {feed_out}, {index_out} "
        f"(duration={format_hms(duration_seconds)}, bytes={audio_length}, "
        f"chapters={len(chapters)}, placeholder={is_placeholder})"
    )


if __name__ == "__main__":
    main()
