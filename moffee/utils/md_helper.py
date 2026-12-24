import os
from urllib.parse import urljoin, urlparse
import re
from typing import List, Optional

# A fenced code block: ``` or ~~~, closed by at least as many of the same character.
# A block that is never closed runs to the end of the text.
CODE_BLOCK = r"""
    ^[ \t]*
    (?P<fence>`{3,}(?=[^`\n]*$)|~{3,}).*
    (?:\n(?:.*\n)*?[ \t]*(?P=fence)[`~]*[ \t]*$|[\s\S]*\Z)
"""
CODE_BLOCK_PATTERN = re.compile(CODE_BLOCK, re.MULTILINE | re.VERBOSE)
CODE_OR_COMMENT_PATTERN = re.compile(
    rf"(?P<code>{CODE_BLOCK})|<!--[\s\S]*?-->|^\s*%%.*$", re.MULTILINE | re.VERBOSE
)


def mark_code_lines(text: str) -> List[bool]:
    """
    Tell for each line of a markdown text whether it belongs to a fenced code block.

    :param text: The markdown text
    :return: One boolean per line, True for the fences and everything between them
    """
    marks = [False] * (text.count("\n") + 1)
    for match in CODE_BLOCK_PATTERN.finditer(text):
        first = text.count("\n", 0, match.start())
        last = first + match.group().count("\n")
        marks[first : last + 1] = [True] * (last + 1 - first)
    return marks


def is_comment(line: str) -> bool:
    """
    Determines if a given line is a Markdown comment.
    Markdown comments are in the format <!-- comment -->

    :param line: The line to check
    :return: True if the line is a comment, False otherwise
    """
    return bool(re.match(r"^\s*<!--.*-->\s*$", line))


def get_header_level(line: str) -> int:
    """
    Determines the header level of a given line.

    :param line: The line to check
    :return: The header level (1-6) if it's a header, 0 otherwise
    """
    match = re.match(r"^(#{1,6})\s", line)
    if match:
        return len(match.group(1))
    else:
        return 0


def is_empty(line: str) -> bool:
    """
    Determines if a given line is an empty line in markdown.
    A line is empty if it is blank or comment only

    :param line: The line to check
    :return: True if the line is empty, False otherwise
    """
    return is_comment(line) or line.strip() == ""


def is_divider(line: str, type: Optional[str] = None) -> bool:
    """
    Determines if a given line is a Markdown divider (horizontal rule, vertical divider, or horizontal divider).

    :param line: The line to check
    :param type: Which type to match, str. e.g. "*" to match "***" only, "<" to match "<->", "=" to match "===".
                 Defaults to None, match any of "*", "-", "_", "<" or "=".
    :return: True if the line is a divider, False otherwise
    """
    stripped_line = line.strip()
    if type is None:
        return bool(re.match(r"^\s*([\*\-\_]{3,}|<->|={3,})\s*$", stripped_line))
    elif type == "*":
        return bool(re.match(r"^\s*\*{3,}\s*$", stripped_line))
    elif type == "-":
        return bool(re.match(r"^\s*\-{3,}\s*$", stripped_line))
    elif type == "_":
        return bool(re.match(r"^\s*_{3,}\s*$", stripped_line))
    elif type == "<":
        return bool(re.match(r"^\s*<->\s*$", stripped_line))
    elif type == "=":
        return bool(re.match(r"^\s*={3,}\s*$", stripped_line))
    else:
        return False


def contains_image(line: str) -> bool:
    """
    Determines if a given line contains a Markdown image.
    Markdown images are in the format ![alt text](image_url)

    :param line: The line to check
    :return: True if the line contains an image, False otherwise
    """
    return bool(re.search(r"!\[.*?\]\(.*?\)", line))


def contains_deco(line: str) -> bool:
    """
    Determines if a given line contains a deco (custom decorator).
    Decos are in the format @(key1=value1, key2=value2, ...)

    :param line: The line to check
    :return: True if the line contains a deco, False otherwise
    """
    return bool(re.match(r"^\s*@\(.*?\)\s*$", line))


def extract_title(document: str) -> Optional[str]:
    """
    Extracts proper title from document.
    The title should be the first-occurred level 1 or 2 heading.

    :param document: The document in markdown
    :return: title if there is one, otherwise None
    """
    for line, in_code in zip(document.split("\n"), mark_code_lines(document)):
        match = re.match(r"(#|##)\s+(.*)", line)
        if match and not in_code:
            return match.group(2).strip()
    return None


def rm_comments(document):
    """
    Remove comments from markdown. Supports html and "%%".
    Code blocks are kept as they are.
    """
    document = CODE_OR_COMMENT_PATTERN.sub(lambda m: m.group("code") or "", document)

    return document.strip()
