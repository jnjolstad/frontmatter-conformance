"""Stdlib-only parser for the flat YAML frontmatter subset used by SKILL.md.

Accepted:
- A block mapping of `key: value` lines. Bare keys match [A-Za-z_][A-Za-z0-9_-]*.
  Duplicate keys are rejected.
- Values: empty (-> None); plain single-line scalar (a ` #` comment is stripped);
  single-quoted; double-quoted (escapes \\ \" \\n \\t only); literal `|` and
  folded `>` block scalars with clip chomping only.
- Full-line comments and blank lines are ignored.
- Scalars are never type-resolved: `3`, `true`, `null`, `~` stay strings.

Rejected with FlatSubsetError (anything outside the subset):
- tabs, CR, indentation outside block scalars, nested mappings or sequences,
  block sequences, flow collections, anchors, aliases, tags, complex keys,
  document markers, multi-line plain or quoted scalars, block scalar indicators
  other than clip, more-indented lines in folded scalars.
"""

import re

__all__ = ["parse", "FlatSubsetError"]


class FlatSubsetError(ValueError):
    """Input is outside the flat frontmatter subset."""


_KEY_RE = re.compile(r"([A-Za-z_][A-Za-z0-9_-]*):(?:[ ]+(.*))?\Z")
_ESCAPES = {"\\": "\\", '"': '"', "n": "\n", "t": "\t"}
_PLAIN_FORBIDDEN_START = frozenset("[]{}&*!|>%@`#,?:")
_COMMENT_RE = re.compile(r"\s#")


def _fail(msg, lineno):
    raise FlatSubsetError(f"line {lineno}: {msg}")


def _is_blank(line):
    return line.strip() == ""


def _is_comment(line):
    return line.lstrip(" ").startswith("#")


def _indent(line):
    return len(line) - len(line.lstrip(" "))


def _is_seq(line):
    return line == "-" or line.startswith("- ")


def parse(text):
    """Parse flat frontmatter text into a dict of str -> str | None."""
    if "\r" in text or "\t" in text:
        raise FlatSubsetError("CR and TAB characters are outside the subset")
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    result = {}
    n = len(lines)
    i = 0
    while i < n:
        line = lines[i]
        lineno = i + 1
        if _is_blank(line) or _is_comment(line):
            i += 1
            continue
        if line.startswith(" "):
            _fail("indented content outside a block scalar", lineno)
        if _is_seq(line):
            _fail("block sequence is outside the subset", lineno)
        m = _KEY_RE.match(line)
        if m is None:
            _fail("line is not a `key: value` mapping entry", lineno)
        key = m.group(1)
        if key in result:
            _fail(f"duplicate key {key!r}", lineno)
        rest = (m.group(2) or "").rstrip(" ")
        i += 1
        if rest == "" or rest.startswith("#"):
            j = i
            while j < n and (_is_blank(lines[j]) or _is_comment(lines[j])):
                j += 1
            if j < n and (lines[j].startswith(" ") or _is_seq(lines[j])):
                _fail(f"nested mapping or sequence under {key!r}", j + 1)
            result[key] = None
            continue
        if rest[0] in "|>":
            value, i = _block_scalar(rest, lines, i, lineno)
        elif rest[0] in "\"'":
            value = _quoted(rest, lineno)
        else:
            value = _plain(rest, lineno)
        result[key] = value
    return result


def _block_scalar(header, lines, i, lineno):
    style = header[0]
    hdr = header[1:].strip()
    if hdr and not hdr.startswith("#"):
        _fail("block scalar indicators other than clip are outside the subset", lineno)
    n = len(lines)
    start = i
    while i < n and (_is_blank(lines[i]) or lines[i].startswith(" ")):
        i += 1
    block = lines[start:i]
    while block and _is_blank(block[-1]):
        block.pop()
    content = [ln for ln in block if not _is_blank(ln)]
    if not content:
        return "", i
    ind = _indent(content[0])
    if any(_indent(ln) < ind for ln in content):
        _fail("block scalar lines indented inconsistently", lineno)
    body = ["" if _is_blank(ln) else ln[ind:] for ln in block]
    if style == "|":
        return "\n".join(body) + "\n", i
    out = []
    pending = 0
    for ln in body:
        if ln == "":
            pending += 1
            continue
        if ln.startswith(" "):
            _fail("more-indented lines in folded scalar are outside the subset", lineno)
        if out:
            out.append("\n" * pending if pending else " ")
        else:
            out.append("\n" * pending)
        out.append(ln)
        pending = 0
    return "".join(out) + "\n", i


def _quoted(rest, lineno):
    q = rest[0]
    out = []
    n = len(rest)
    k = 1
    if q == "'":
        while k < n:
            c = rest[k]
            if c == "'":
                if k + 1 < n and rest[k + 1] == "'":
                    out.append("'")
                    k += 2
                    continue
                return _after_quote("".join(out), rest[k + 1:], lineno)
            out.append(c)
            k += 1
    else:
        while k < n:
            c = rest[k]
            if c == "\\":
                if k + 1 >= n or rest[k + 1] not in _ESCAPES:
                    _fail("unsupported escape in double-quoted scalar", lineno)
                out.append(_ESCAPES[rest[k + 1]])
                k += 2
                continue
            if c == '"':
                return _after_quote("".join(out), rest[k + 1:], lineno)
            out.append(c)
            k += 1
    _fail("unterminated quoted scalar (multi-line quoted scalars are outside the subset)", lineno)


def _after_quote(value, tail, lineno):
    if tail.strip() == "" or re.match(r"\s#", tail):
        return value
    _fail("content after closing quote", lineno)


def _plain(rest, lineno):
    if rest[0] in _PLAIN_FORBIDDEN_START or _is_seq(rest):
        _fail("plain scalar starts with an indicator character outside the subset", lineno)
    m = _COMMENT_RE.search(rest)
    if m:
        rest = rest[: m.start()].rstrip(" ")
    if ": " in rest or rest.endswith(":"):
        _fail("mapping indicator inside plain scalar", lineno)
    return rest
