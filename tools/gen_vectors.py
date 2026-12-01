"""Regenerate vectors/*.json.

Run from the project root:
    /home/joar/.local/bin/uv run --with pyyaml --no-project python tools/gen_vectors.py

Flat-subset expectations (`expected`, or REJECT) are hand-written below.
PyYAML fields (`pyyaml_verdict`, `pyyaml_expected`) are recorded from the oracle
at generation time; tests/test_conformance.py re-checks them on every run.
"""

import json
import pathlib
import sys

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

REJECT = object()  # sentinel: the flat subset must reject this input

# (id, frontmatter, expected-or-REJECT, description)
CASES = [
    # ---- accepted by the flat subset ----
    ("basic-scalars", "name: skill-x\ndescription: Does a thing.\n",
     {"name": "skill-x", "description": "Does a thing."}, "Plain string scalars"),
    ("empty-value", "name: x\nempty:\n",
     {"name": "x", "empty": None}, "Key with no value is null"),
    ("empty-value-comment", "name: x\nempty: # no value\n",
     {"name": "x", "empty": None}, "Empty value followed by a comment is null"),
    ("comment-lines", "# top comment\nname: x\n# between\ndescription: y\n",
     {"name": "x", "description": "y"}, "Full-line comments are ignored"),
    ("trailing-comment-plain", "name: x # note\n",
     {"name": "x"}, "Space-hash starts a comment on a plain value"),
    ("hash-without-space", "tag: a#b\n",
     {"tag": "a#b"}, "A # not preceded by a space is part of the value"),
    ("double-quoted-colon-hash", 'description: "Use: colon # not comment"\n',
     {"description": "Use: colon # not comment"}, "Double-quoted value may hold ': ' and ' #'"),
    ("double-quoted-escapes", 'msg: "a\\nb \\"q\\" \\\\"\n',
     {"msg": 'a\nb "q" \\'}, "Double-quoted escapes \\n, \\\", and \\\\"),
    ("single-quoted-doubled-quote", "title: 'it''s here'\n",
     {"title": "it's here"}, "Doubled single quote is one quote"),
    ("single-quoted-hash", "x: 'a # b'\n",
     {"x": "a # b"}, "Hash inside single quotes is literal"),
    ("quoted-trailing-comment", 'x: "v" # note\n',
     {"x": "v"}, "Comment after closing quote"),
    ("quoted-empty", 'name: ""\n',
     {"name": ""}, "Empty double-quoted string"),
    ("quoted-number-stays-string", 'version: "3"\n',
     {"version": "3"}, "Quoted number is a string in both"),
    ("literal-clip", "description: |\n  line one\n  line two\nname: x\n",
     {"description": "line one\nline two\n", "name": "x"}, "Literal block, clip chomping"),
    ("literal-internal-blank", "d: |\n  a\n\n  b\nn: x\n",
     {"d": "a\n\nb\n", "n": "x"}, "Literal block keeps internal blank line"),
    ("literal-trailing-blanks", "d: |\n  a\n\n\nn: x\n",
     {"d": "a\n", "n": "x"}, "Trailing blank lines dropped (clip)"),
    ("literal-empty", "d: |\nn: x\n",
     {"d": "", "n": "x"}, "Literal block with no content"),
    ("folded-single-paragraph", "d: >\n  one\n  two\n  three\nn: x\n",
     {"d": "one two three\n", "n": "x"}, "Folded lines join with spaces"),
    ("folded-one-blank", "d: >\n  one\n  two\n\n  three\nn: x\n",
     {"d": "one two\nthree\n", "n": "x"}, "One blank line folds to a newline"),
    ("folded-two-blanks", "d: >\n  a\n\n\n  b\nn: x\n",
     {"d": "a\n\nb\n", "n": "x"}, "N blank lines fold to N newlines"),
    ("folded-leading-blank", "d: >\n\n  a\n  b\nn: x\n",
     {"d": "\na b\n", "n": "x"}, "Leading blank line in folded block"),
    ("key-hyphen-underscore", "allowed-tools: x\nmy_key: y\n",
     {"allowed-tools": "x", "my_key": "y"}, "Bare keys may contain - and _"),
    ("url-value", "homepage: https://example.com/a\n",
     {"homepage": "https://example.com/a"}, "Colon without following space is plain"),
    ("dash-prefix-value", "x: -foo\n",
     {"x": "-foo"}, "Plain value may start with - when not '- '"),
    ("unicode-value", "title: Café – naïve\n",
     {"title": "Café – naïve"}, "Non-ASCII plain value"),
    ("surrounding-spaces", "name:    spaced   \n",
     {"name": "spaced"}, "Surrounding spaces are trimmed"),
    ("empty-frontmatter", "",
     {}, "Empty frontmatter is an empty mapping in the subset"),
    ("comment-only", "# just a comment\n",
     {}, "Comment-only frontmatter is an empty mapping in the subset"),
    ("plain-true-stays-string", "enabled: true\n",
     {"enabled": "true"}, "Bare true stays a string in the subset"),
    ("plain-yes-stays-string", "flag: yes\n",
     {"flag": "yes"}, "Bare yes stays a string (YAML 1.1 resolves it to bool)"),
    ("plain-null-stays-string", "x: null\n",
     {"x": "null"}, "Bare null stays a string"),
    ("plain-tilde-stays-string", "x: ~\n",
     {"x": "~"}, "Bare ~ stays a string"),
    ("plain-int-stays-string", "count: 3\n",
     {"count": "3"}, "Bare int stays a string"),
    ("plain-float-stays-string", "version: 1.0\n",
     {"version": "1.0"}, "Bare float stays a string"),

    # ---- rejected by the flat subset ----
    ("reject-nested-mapping", "meta:\n  name: x\n", REJECT,
     "Indented mapping under a key"),
    ("reject-indented-sequence", "tags:\n  - a\n  - b\n", REJECT,
     "Indented block sequence under a key"),
    ("reject-sequence-same-indent", "tags:\n- a\n- b\n", REJECT,
     "Block sequence at the key's own indentation"),
    ("reject-top-level-sequence", "- a\n- b\n", REJECT,
     "Frontmatter that is a sequence"),
    ("reject-flow-sequence", "tags: [a, b]\n", REJECT,
     "Flow sequence"),
    ("reject-flow-mapping", "meta: {name: x}\n", REJECT,
     "Flow mapping"),
    ("reject-anchor", "a: &x 1\nb: *x\n", REJECT,
     "Anchor and alias"),
    ("reject-undefined-alias", "x: *foo\n", REJECT,
     "Alias with no anchor (invalid in both)"),
    ("reject-tag", "a: !!str 1\n", REJECT,
     "Explicit tag"),
    ("reject-duplicate-key", "name: a\nname: b\n", REJECT,
     "Duplicate key (PyYAML silently keeps the last)"),
    ("reject-mapping-indicator-in-plain", "description: Use when: thing happens\n", REJECT,
     "Plain value containing ': ' (invalid in both)"),
    ("reject-multiline-plain", "x: a\n  b\n", REJECT,
     "Multi-line plain scalar"),
    ("reject-multiline-quoted", 'x: "a\n  b"\n', REJECT,
     "Multi-line double-quoted scalar"),
    ("reject-tab-in-value", "x: a\tb\n", REJECT,
     "Tab character"),
    ("reject-document-marker", "---\nname: x\n", REJECT,
     "Document start marker inside frontmatter"),
    ("reject-block-indicator-strip", "d: |-\n  a\n", REJECT,
     "Literal block with strip chomping"),
    ("reject-key-with-space", "my key: x\n", REJECT,
     "Key containing a space"),
    ("reject-quoted-key", '"name": x\n', REJECT,
     "Quoted key"),
    ("reject-no-space-after-colon", "name:x\n", REJECT,
     "Missing space after colon (YAML: a bare string, not a mapping)"),
    ("reject-complex-key", "? a\n: b\n", REJECT,
     "Explicit complex key"),
    ("reject-indented-top-key", "  name: x\n", REJECT,
     "Top-level key with leading indentation"),
    ("reject-question-indicator-plain", "x: ?foo\n", REJECT,
     "Plain value starting with ?"),
    ("reject-backtick-start", "x: `foo\n", REJECT,
     "Reserved indicator at start of plain value (invalid in both)"),
    ("reject-folded-more-indented", "d: >\n  a\n    b\n", REJECT,
     "More-indented line inside folded scalar"),
    ("reject-unterminated-quote", 'x: "abc\n', REJECT,
     "Unterminated double quote (invalid in both)"),
    ("reject-trailing-after-quote", 'x: "a" b\n', REJECT,
     "Content after closing quote (invalid in both)"),
]


def oracle(text):
    try:
        return "accept", yaml.safe_load(text)
    except yaml.YAMLError:
        return "reject", None


def main():
    vec_dir = ROOT / "vectors"
    vec_dir.mkdir(exist_ok=True)
    for old in vec_dir.glob("*.json"):
        old.unlink()
    for vid, fm, expected, desc in CASES:
        fv = "reject" if expected is REJECT else "accept"
        ov, oval = oracle(fm)
        rec = {"id": vid, "description": desc, "frontmatter": fm, "verdict": fv}
        if fv == "accept":
            rec["expected"] = expected
        rec["pyyaml_verdict"] = ov
        if ov == "accept":
            rec["pyyaml_expected"] = oval
        if fv == ov and (fv == "reject" or expected == oval):
            rec["oracle_policy"], rec["divergence"] = "agree", "none"
        else:
            rec["oracle_policy"] = "divergent"
            if fv == "reject" and ov == "accept":
                rec["divergence"] = "flat_stricter"
            elif fv == "accept" and ov == "accept":
                rec["divergence"] = "value_differs"
            else:
                rec["divergence"] = "flat_looser"  # must never happen
        (vec_dir / f"{vid}.json").write_text(
            json.dumps(rec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"{vid:36} flat={fv:7} pyyaml={ov:7} {rec['oracle_policy']:9} {rec['divergence']}")


if __name__ == "__main__":
    main()
