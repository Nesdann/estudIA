"""Pure Markdown splitting utilities for the study-material bank."""

from dataclasses import dataclass
import hashlib
import re

from ..config import settings


HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
FENCE = re.compile(r"^\s*(```|~~~)")


@dataclass
class PieceDraft:
    position: int
    part: int
    heading_path: str
    text: str
    word_count: int
    start_offset: int
    content_hash: str


def _words(text: str) -> list[str]:
    return text.split()


def _normalize(text: str) -> str:
    lines = [line.rstrip() for line in text.splitlines()]
    out: list[str] = []
    blank = 0
    for line in lines:
        if not line:
            blank += 1
            if blank <= 2:
                out.append("")
        else:
            blank = 0
            out.append(line)
    return "\n".join(out).strip()


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _draft(position: int, part: int, heading_path: str, text: str, start_offset: int) -> PieceDraft:
    text = _normalize(text)
    words = len(_words(text))
    return PieceDraft(position, part, heading_path, text, words, start_offset, _hash(text))


def split_markdown(text: str, file_name: str) -> tuple[list[PieceDraft], list[str]]:
    """Split Markdown into sections and bounded pieces. This function has no Gemini dependency."""
    text = _normalize(text)
    warnings: list[str] = []
    headings: list[tuple[int, str, int]] = []
    in_fence = False

    offset = 0
    for line in text.splitlines(keepends=True):
        content = line.rstrip("\n")
        if FENCE.match(content):
            in_fence = not in_fence
        elif not in_fence:
            match = HEADING.match(content)
            if match:
                headings.append((len(match.group(1)), match.group(2).strip(), offset))
        offset += len(line)

    title_rule = (
        len([h for h in headings if h[0] == 1]) == 1
        and len([h for h in headings if h[0] == 2]) >= 2
    )

    if not headings:
        drafts = _split_without_structure(text, file_name)
        return drafts, ["A file had no usable headings and was split by paragraphs."]

    sections: list[dict] = []
    stack: dict[int, str] = {}

    for i, (level, title, start) in enumerate(headings):
        if title_rule and level == 1:
            continue

        while stack and max(stack) >= level:
            del stack[max(stack)]
        stack[level] = title

        path_levels = [stack[key] for key in sorted(stack) if not (title_rule and key == 1)]
        heading_path = " > ".join(path_levels) if path_levels else title

        boundary = len(text)
        first_child = None
        for j in range(i + 1, len(headings)):
            next_level, _, next_start = headings[j]
            if next_level <= level:
                boundary = next_start
                break
            if first_child is None:
                first_child = next_start

        body_end = first_child if first_child is not None else boundary
        body = text[start:body_end]
        first_newline = body.find("\n")
        body = body[first_newline + 1:] if first_newline >= 0 else ""

        if first_child is None:
            sections.append({
                "level": level,
                "title": title,
                "body": _normalize(body),
                "path": heading_path,
                "start": start,
            })
        else:
            intro = _normalize(body)
            if len(_words(intro)) >= settings.min_words:
                sections.append({
                    "level": level,
                    "title": title,
                    "body": intro,
                    "path": heading_path,
                    "start": start,
                })

    leaf_sections = sections

    raw: list[PieceDraft] = []
    position = 0
    for section in leaf_sections:
        body = section["body"]
        if not body:
            continue
        count = len(_words(body))
        if count > settings.max_words:
            for part, chunk in enumerate(_split_paragraphs(body, settings.target_words), 1):
                raw.append(_draft(position, part, section["path"], chunk, section["start"]))
                position += 1
        else:
            raw.append(_draft(position, 1, section["path"], body, section["start"]))
            position += 1

    if not raw:
        if text:
            raw = [_draft(0, 1, file_name, text, 0)]

    # Merge pieces that are smaller than MIN_WORDS with their neighbor.
    i = 0
    while i < len(raw):
        if raw[i].word_count >= settings.min_words:
            i += 1
            continue
        if i + 1 < len(raw):
            first_heading = raw[i].heading_path.split(" > ")[-1]
            second_heading = raw[i + 1].heading_path.split(" > ")[-1]
            combined = raw[i].text
            if f"## {first_heading}" not in combined:
                combined = f"## {first_heading}\n{combined}"
            if f"## {second_heading}" not in raw[i + 1].text:
                second_text = f"## {second_heading}\n{raw[i + 1].text}"
            else:
                second_text = raw[i + 1].text
            combined = combined + "\n\n" + second_text
            raw[i:i + 2] = [_draft(raw[i].position, 1, raw[i].heading_path, combined, raw[i].start_offset)]
        elif i > 0:
            previous_heading = raw[i - 1].heading_path.split(" > ")[-1]
            current_heading = raw[i].heading_path.split(" > ")[-1]
            previous_text = raw[i - 1].text
            if f"## {previous_heading}" not in previous_text:
                previous_text = f"## {previous_heading}\n{previous_text}"
            current_text = raw[i].text
            if f"## {current_heading}" not in current_text:
                current_text = f"## {current_heading}\n{current_text}"
            combined = previous_text + "\n\n" + current_text
            raw[i - 1:i + 1] = [_draft(raw[i - 1].position, 1, raw[i - 1].heading_path, combined, raw[i - 1].start_offset)]
        else:
            break

    # Reapply stable contiguous positions.
    for position, draft in enumerate(raw):
        draft.position = position
    return raw, warnings


def _split_paragraphs(text: str, target: int) -> list[str]:
    paragraphs = re.split(r"\n\s*\n", text.strip())
    chunks: list[str] = []
    current: list[str] = []
    current_words = 0
    in_fence = False
    for paragraph in paragraphs:
        for line in paragraph.splitlines():
            if FENCE.match(line.strip()):
                in_fence = not in_fence
        words = len(_words(paragraph))
        if current and current_words + words > target:
            chunks.append("\n\n".join(current))
            current = []
            current_words = 0
        current.append(paragraph)
        current_words += words
    if current:
        chunks.append("\n\n".join(current))
    return chunks or [text]


def _split_without_structure(text: str, file_name: str) -> list[PieceDraft]:
    chunks = _split_paragraphs(text, settings.target_words)
    drafts = []
    for i, chunk in enumerate(chunks, 1):
        drafts.append(_draft(i - 1, i, f"{file_name} > Part {i}", chunk, 0))
    return drafts
