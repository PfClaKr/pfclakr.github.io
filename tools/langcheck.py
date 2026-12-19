#!/usr/bin/env python3
"""Spelling and grammar check of en/fr posts against a LanguageTool server.
Server: `docker run --rm -p 8010:8010 erikvl87/languagetool:6.8` (or LANGTOOL_URL).
Usage: python3 tools/langcheck.py content/posts/.../en.md [--format rdjsonl]
"""

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

LANGS = {"en.md": "en-GB", "fr.md": "fr"}

# Rules and categories that only flag house style or markdown leftovers.
DISABLED_RULES = [
    "WHITESPACE_RULE",
    "CONSECUTIVE_SPACES",
    "SENTENCE_WHITESPACE",
    "COMMA_PARENTHESIS_WHITESPACE",
    "UNPAIRED_BRACKETS",
    "EN_UNPAIRED_BRACKETS",
    "EN_UNPAIRED_QUOTES",
    "EN_QUOTES",
    "DASH_RULE",
    "ARROWS",
    "UPPERCASE_SENTENCE_START",
    "PUNCTUATION_PARAGRAPH_END",
    "ENGLISH_WORD_REPEAT_BEGINNING_RULE",
    "COMMA_COMPOUND_SENTENCE",
    "COMMA_COMPOUND_SENTENCE_2",
    "A_INSTALL",
    "A_INFINITIVE",
    "FRENCH_WHITESPACE",
    "APOS_TYP",
    "POINT",
    "D_N_E_OU_E",
    "ACCORD_SUJET_VERBE",
]
DISABLED_CATEGORIES = [
    "STYLE",
    "REPETITIONS_STYLE",
    "BRE_STYLE_OXFORD_SPELLING",
    "PONCTUATION_VIRGULE",
    "CAT_TOURS_CRITIQUES",
    "CAT_TYPOGRAPHIE",
]
CHUNK_CHARS = 12000
WORDS_FILE = Path(__file__).with_name("langcheck-words.txt")

FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
BLOCK_PREFIX = re.compile(
    r"^(?:\s*>\s?)*"  # blockquotes
    r"(?:\s*(?:[-*+]|\d+[.)])\s+(?:\[[ xX]\]\s+)?"  # list items, task boxes
    r"|\s*#{1,6}\s+"  # headings
    r"|\s*\[\^[^\]]+\]:\s*)?"  # footnote definitions
)
INLINE = re.compile(
    r"(?P<code>(`+).+?\2)"
    r"|(?P<image>!\[[^\]]*\]\([^)]*\))"
    r"|(?P<lopen>\[)(?=[^\]]*\]\([^)]*\))"
    r"|(?P<lclose>\]\([^)]*\))"
    r"|(?P<footref>\[\^[^\]]+\])"
    r"|(?P<url><?https?://[^\s)>]+>?)"
    r"|(?P<html></?[A-Za-z][^>]*>|<!--.*?-->)"
    r"|(?P<entity>&[a-z]+;|&#\d+;)"
    r"|(?P<escape>\\(?=[^\w\s]))"
    r"|(?P<emph>\*{1,3}|~~|(?<!\w)_{1,3}|_{1,3}(?!\w))"
)
FRONT_TEXT = re.compile(r'^((?:title|description)\s*=\s*")(.*)("\s*)$')


def text(s):
    return {"text": s}


def markup(s, interpret=None):
    part = {"markup": s}
    if interpret is not None:
        part["interpretAs"] = interpret
    return part


def inline(line):
    """Splits one line of prose into text and markup parts."""
    parts, pos = [], 0
    for m in INLINE.finditer(line):
        if m.start() > pos:
            parts.append(text(line[pos:m.start()]))
        kind = m.lastgroup
        if kind == "code":
            parts.append(markup(m.group(), "code"))
        elif kind == "entity":
            parts.append(markup(m.group(), " "))
        elif kind == "url":
            parts.append(markup(m.group(), "URL"))
        else:
            parts.append(markup(m.group()))
        pos = m.end()
    if pos < len(line):
        parts.append(text(line[pos:]))
    return parts


def annotate(src):
    """Yields (line_start_offset, parts) for each line of a post."""
    lines = src.splitlines(keepends=True)
    i, offset, fence = 0, 0, None
    if lines and lines[0].strip() in ("+++", "---"):
        delim = lines[0].strip()
        end = next((j for j in range(1, len(lines)) if lines[j].strip() == delim), 0)
        for j in range(end + 1):
            body = lines[j].rstrip("\n")
            m = FRONT_TEXT.match(body)
            parts = [markup(m.group(1)), text(m.group(2)), markup(m.group(3))] if m else [markup(body)]
            yield offset, parts + [markup(lines[j][len(body):], "\n\n")]
            offset += len(lines[j])
        i = end + 1

    for line in lines[i:]:
        body = line.rstrip("\n")
        nl = line[len(body):]
        stripped = body.strip()
        m = FENCE.match(body)
        if fence:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence):
                fence = None
            parts = [markup(body), markup(nl, "\n\n")]
        elif m:
            fence = m.group(1)
            parts = [markup(body), markup(nl, "\n\n")]
        elif stripped.startswith(":::"):
            # `:::warning Title` keeps the title as text.
            am = re.match(r"(\s*:::\w*\[?)([^\]]*)(\]?\s*)$", body)
            parts = [markup(am.group(1)), text(am.group(2)), markup(am.group(3))] if am else [markup(body)]
            parts.append(markup(nl, "\n\n"))
        elif stripped.startswith("|"):
            if re.fullmatch(r"[|:\-\s]+", stripped):
                parts = [markup(body)]
            else:
                parts = []
                for cell in re.split(r"(\|)", body):
                    parts += [markup(cell, "\n\n")] if cell == "|" else inline(cell)
            parts.append(markup(nl, "\n\n"))
        elif re.match(r"\s*(?:>\s*)*\[!\w+\]", body) or re.match(r"\s*<", body):
            parts = [markup(body), markup(nl, "\n\n")]
        else:
            prefix = BLOCK_PREFIX.match(body).group()
            parts = [markup(prefix, "\n\n")] if prefix else []
            parts += inline(body[len(prefix):])
            heading = re.match(r"(?:\s*>)*\s*#", prefix)
            parts.append(markup(nl, "\n\n") if heading else text(nl))
        yield offset, [p for p in parts if p.get("text") or p.get("markup")]
        offset += len(line)


def chunks(src):
    """Groups lines into requests that end at a blank line."""
    start, parts, size = 0, [], 0
    for off, line_parts in annotate(src):
        if not parts:
            start = off
        parts += line_parts
        size += sum(len(p.get("text", p.get("markup", ""))) for p in line_parts)
        blank = not any(p.get("text", "").strip() for p in line_parts)
        if size > CHUNK_CHARS and blank:
            yield start, parts
            parts, size = [], 0
    if parts:
        yield start, parts


def utf16_to_index(s):
    """Maps UTF-16 offsets (what LanguageTool returns) to str indices."""
    table, u = {}, 0
    for i, ch in enumerate(s):
        table[u] = i
        u += 2 if ord(ch) > 0xFFFF else 1
    table[u] = len(s)
    return table


def check(url, lang, parts):
    data = urllib.parse.urlencode({
        "language": lang,
        "data": json.dumps({"annotation": parts}),
        "disabledRules": ",".join(DISABLED_RULES),
        "disabledCategories": ",".join(DISABLED_CATEGORIES),
    }).encode()
    with urllib.request.urlopen(f"{url}/v2/check", data, timeout=120) as r:
        return json.load(r)["matches"]


def wait_for(url, seconds):
    deadline = time.time() + seconds
    while True:
        try:
            urllib.request.urlopen(f"{url}/v2/languages", timeout=5).close()
            return
        except (urllib.error.URLError, OSError):
            if time.time() > deadline:
                sys.exit(f"LanguageTool is not reachable at {url}")
            time.sleep(2)


def load_words():
    if not WORDS_FILE.exists():
        return set()
    lines = WORDS_FILE.read_text(encoding="utf-8").splitlines()
    return {w.strip().lower() for w in lines if w.strip() and not w.startswith("#")}


def skip_spelling(word, words):
    """Known words, acronyms, and anything that looks like code."""
    if any(w.lower() in words for w in word.split()):
        return True
    if re.fullmatch(r"[A-Z][A-Z0-9-]+s?", word):
        return True
    return bool(re.search(r"[\d_./\\@$%<>=]|[a-z][A-Z]", word))


def position(src, index):
    """1-based line and UTF-8 byte column of a str index."""
    line_start = src.rfind("\n", 0, index) + 1
    line = src.count("\n", 0, index) + 1
    return line, len(src[line_start:index].encode()) + 1


def token_at(src, a, b):
    """The whole token around a match: `oh-my-zsh`, not `my`."""
    while a > 0 and re.match(r"[\w.-]", src[a - 1]):
        a -= 1
    while b < len(src) and re.match(r"[\w-]", src[b]):
        b += 1
    return src[a:b].strip("-").rstrip(".")


def code_ranges(parts, start):
    """Inline code and URLs plus the word gap around them (`an `int``)."""
    ranges, pos = [], start
    for p in parts:
        s = p.get("text", p.get("markup", ""))
        if p.get("interpretAs") in ("code", "URL"):
            ranges.append((pos - 2, pos + len(s) + 2))
        pos += len(s)
    return ranges


def findings(path, url, words):
    src = Path(path).read_text(encoding="utf-8")
    lang = LANGS[Path(path).name]
    for start, parts in chunks(src):
        chunk = "".join(p.get("text", p.get("markup", "")) for p in parts)
        index = utf16_to_index(chunk)
        code = code_ranges(parts, start)
        for m in check(url, lang, parts):
            a = start + index[m["offset"]]
            b = start + index[m["offset"] + m["length"]]
            word = src[a:b]
            if any(a < ce and cs < b for cs, ce in code):
                continue
            if m["rule"].get("issueType") == "misspelling":
                if skip_spelling(word, words) or skip_spelling(token_at(src, a, b), words):
                    continue
            yield {"path": path, "src": src, "start": a, "end": b, "word": word, "match": m}


def to_rdjson(f):
    m, src = f["match"], f["src"]
    sl, sc = position(src, f["start"])
    el, ec = position(src, f["end"])
    rng = {"start": {"line": sl, "column": sc}, "end": {"line": el, "column": ec}}
    out = {
        "message": m["message"],
        "location": {"path": f["path"], "range": rng},
        "severity": "WARNING",
        "code": {"value": m["rule"]["id"]},
    }
    if m["replacements"] and sl == el:
        out["suggestions"] = [{"range": rng, "text": m["replacements"][0]["value"]}]
    return json.dumps(out, ensure_ascii=False)


def to_text(f):
    m = f["match"]
    line, col = position(f["src"], f["start"])
    fixes = ", ".join(r["value"] for r in m["replacements"][:3])
    hint = f" → {fixes}" if fixes else ""
    return f"{f['path']}:{line}:{col}: [{m['rule']['id']}] {m['message']} «{f['word']}»{hint}"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="*")
    ap.add_argument("--format", choices=["text", "rdjsonl"], default="text")
    ap.add_argument("--wait", type=int, default=0, help="seconds to wait for the server")
    args = ap.parse_args()

    url = os.environ.get("LANGTOOL_URL", "http://localhost:8010").rstrip("/")
    files = [f for f in args.files if Path(f).name in LANGS]
    if not files:
        return
    wait_for(url, args.wait)
    words, count = load_words(), 0
    for path in files:
        for f in findings(path, url, words):
            print(to_rdjson(f) if args.format == "rdjsonl" else to_text(f))
            count += 1
    print(f"{count} issue(s) in {len(files)} file(s)", file=sys.stderr)


if __name__ == "__main__":
    main()
