# frontmatter-conformance

Test vectors for the flat YAML frontmatter subset used by SKILL.md files, checked
against PyYAML (`yaml.safe_load`) as the oracle.

## Layout

- `flat_parser.py`: stdlib-only parser for the flat subset (Python 3.10+).
- `vectors/*.json`: one vector per file: `frontmatter`, `verdict` (flat), `expected`
  (when accepted), `pyyaml_verdict`, `pyyaml_expected`, `oracle_policy`, `divergence`.
- `tools/gen_vectors.py`: regenerates `vectors/`; records PyYAML output at generation time.
- `tests/test_conformance.py`: shape checks, flat-vs-expected, oracle-vs-recorded,
  divergence labels, and the rule that the flat subset never accepts what YAML rejects.

## Run

    /home/joar/.local/bin/uv run --with pyyaml --no-project python -m unittest

Regenerate vectors:

    /home/joar/.local/bin/uv run --with pyyaml --no-project python tools/gen_vectors.py

## Subset

Accepted: block mapping of `key: value` lines; bare keys `[A-Za-z_][A-Za-z0-9_-]*`;
empty value (null); plain single-line scalars with ` #` comments; single-quoted;
double-quoted (escapes `\\ \" \n \t`); `|` and `>` block scalars with clip chomping;
full-line comments; blank lines. Duplicate keys are rejected.

Scalars are always strings (never type-resolved).

Rejected: tabs/CR, indentation outside block scalars, nested mappings and sequences,
block and flow sequences, flow mappings, anchors, aliases, tags, complex keys,
document markers, multi-line plain or quoted scalars, block indicators other than clip,
more-indented lines in folded scalars.

## Results vs. PyYAML

Coverage: 60 vectors (34 accepted by flat, 26 rejected). All pass.

Agreement: 32 of 60 vectors (26 accepted with identical values, 6 rejected by both).
Divergent: 28 (20 flat-stricter, 8 value-typing or empty-input differences).

Where they disagree, the flat subset is always stricter or differently typed. It never accepts
something PyYAML rejects (enforced by test).

1. **Flat rejects, PyYAML accepts (stricter, 20 vectors).** Nested mappings, block/flow sequences,
   flow mappings, anchors, tags, duplicate keys (PyYAML silently keeps the last),
   multi-line scalars, quoted keys, keys with spaces, `name:x`, complex keys,
   document markers, `|-`/`>` strip chomping, indented top-level keys, `?foo` plain values,
   and more-indented folded lines.
2. **Typing.** Flat returns strings for `true`, `yes`, `null`, `~`, `3`, `1.0`.
   PyYAML returns bool, None, int, and float. Empty frontmatter and comment-only
   frontmatter give `{}` in flat, `None` in PyYAML.

## Acceptable for SKILL.md?

- Stricter rejections: acceptable. SKILL.md frontmatter is a flat name/description/
  metadata mapping. Failing loudly on nested or duplicate-key input is safer than the silent
  last-wins behavior of PyYAML. Callers must not expect nested YAML.
- String-only typing: acceptable only if consumers read SKILL.md fields as strings
  (e.g. `allowed-tools`, `description`). A consumer that needs a boolean or number must
  parse it itself. Empty input should be treated as `{}`, not `None`.
- Known stub gaps: whitespace-only lines with extra indentation inside block scalars
  become empty lines, which PyYAML would keep as spaces. This is not covered by a vector.

## Limits

- Vectors are hand-written. PyYAML fields are recorded at generation time and
  re-checked on every test run. PyYAML is unpinned (`uv --with pyyaml`), so the resolved
  version can change.
- Only the flat subset is tested. Full YAML conformance is out of scope.
