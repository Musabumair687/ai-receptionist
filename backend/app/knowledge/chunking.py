import re
from collections.abc import Iterator

MAX_BYTES = 1800
_HEADING = re.compile(r"^(#{1,6})[ \t]+(.+?)\s*#*\s*$")
_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9])")


def _size(text: str) -> int:
    return len(text.encode("utf-8"))


def _pack(parts: list[str], budget: int, separator: str) -> Iterator[str]:
    current = ""
    for part in parts:
        if _size(part) > budget:
            raise ValueError("A chunk unit exceeds the available embedding budget")
        candidate = separator.join((current, part)) if current else part
        if _size(candidate) > budget:
            yield current
            current = part
        else:
            current = candidate
    if current:
        yield current


def _prose(paragraph: str, budget: int) -> Iterator[str]:
    if _size(paragraph) <= budget:
        yield paragraph
        return
    sentences = _SENTENCE.split(paragraph)
    units = []
    for sentence in sentences:
        if _size(sentence) <= budget:
            units.append(sentence)
        else:
            units.extend(_pack(sentence.split(), budget, " "))
    previous = ""
    for piece in _pack(units, budget, " "):
        tail = _SENTENCE.split(previous)[-1] if previous else ""
        if tail and _size(tail) <= 240 and _size(f"{tail} {piece}") <= budget:
            yield f"{tail} {piece}"
        else:
            yield piece
        previous = piece


def _table(lines: list[str], budget: int) -> Iterator[str]:
    body = "\n".join(lines)
    if _size(body) <= budget:
        yield body
        return
    header = "\n".join(lines[:2])
    if len(lines) < 3 or not re.fullmatch(r"[|:\-\s]+", lines[1]):
        raise ValueError("Oversized table needs a Markdown header and separator")
    remaining = budget - _size(header) - 1
    for rows in _pack(lines[2:], remaining, "\n"):
        yield f"{header}\n{rows}"


def _section_chunks(lines: list[str], budget: int) -> Iterator[str]:
    blocks: list[str] = []
    paragraph: list[str] = []
    for line in [*lines, ""]:
        if not line.strip():
            if paragraph:
                blocks.append("\n".join(paragraph))
                paragraph = []
            continue
        if paragraph and line.strip().startswith("|") != paragraph[-1].strip().startswith("|"):
            blocks.append("\n".join(paragraph))
            paragraph = []
        paragraph.append(line.strip())

    prose: list[str] = []
    for block in blocks:
        if block.startswith("|"):
            yield from _pack(prose, budget, "\n\n")
            prose = []
            yield from _table(block.splitlines(), budget)
        else:
            prose.extend(_prose(block, budget))
    yield from _pack(prose, budget, "\n\n")


def split_markdown(title: str, markdown: str) -> Iterator[tuple[str, str]]:
    """Keep Markdown sections and table headers intact within the UTF-8 limit."""
    sections: list[tuple[str, list[str]]] = []
    headings: list[tuple[int, str]] = []
    lines: list[str] = []
    for line in markdown.splitlines():
        heading = _HEADING.match(line)
        if heading:
            sections.append((" > ".join(name for _, name in headings), lines))
            lines = []
            level = len(heading[1])
            while headings and headings[-1][0] >= level:
                headings.pop()
            headings.append((level, heading[2]))
        else:
            lines.append(line)
    sections.append((" > ".join(name for _, name in headings), lines))

    for heading, section in sections:
        prefix = f"{title}\n{heading}\n\n" if heading and heading != title else f"{title}\n\n"
        budget = MAX_BYTES - _size(prefix)
        if budget <= 0:
            raise ValueError("Document title and headings exceed the embedding budget")
        for body in _section_chunks(section, budget):
            yield heading, prefix + body
