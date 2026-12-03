# Content schema v1 (author form)

The agent writes one standalone **content JSON file** (strict JSON: double
quotes, no trailing commas) and hands it to `scripts/build_deck.py`, which
validates it, expands real code from its source, tokenizes code lines, and
splices the result into `assets/deck-template.html`. The agent never touches
the template or the generated HTML.

```bash
python3 scripts/build_deck.py content.json -o deck-<slug>.html [--repo DIR]
python3 scripts/build_deck.py content.json --check-only [--repo DIR]
```

`--check-only` runs every check, including the JavaScript syntax check on
the assembled output, but writes nothing. On any error the builder writes
nothing at all. All builder messages are in English.

This document describes the **author form** — what you write. The builder
converts it into an **embedded form** inside the deck (see
[Embedded form](#embedded-form-what-the-builder-produces)).

## Top level

```json
{
  "schemaVersion": 1,
  "lang": "en",
  "header": { "sub": "<repo> · <one line about the change>", "tag": "optional badge" },
  "drawerTitle": "What this change touched",
  "waivers": [ { "phrase": "drawer", "reason": "the code under discussion implements a drawer component" } ],
  "slides": [ ]
}
```

| Field | Required | Notes |
|---|---|---|
| `schemaVersion` | yes | Must equal `1`. |
| `lang` | yes | `"en"` or `"zh"`. The deck UI strings and every wording-dependent check (flow narration, reason words, duplicate detection, annotation length) follow this language. Write the deck in the user's language. |
| `header` | yes | Object with `sub` (required string) and `tag` (optional string). |
| `drawerTitle` | no | String. Title of the directory drawer. |
| `waivers` | no | Flow-check waivers; see [Waivers](#waivers). |
| `slides` | yes | Non-empty array of scenes, in play order. |

**`header.title` is not part of the schema.** The template hardcodes the
brand text "Teach Me The Code" in the page header, and the engine never
reads a title from the content. If `header.title` is present and equal to
`"Teach Me The Code"` the builder strips it; if it is present with any
other value the builder errors. The brand string is "Teach Me The Code"
only — a Chinese rendering of the brand name must appear nowhere in the
content, and the builder errors if one does.

## Scene order

Scenes must appear in this order (ranks non-decreasing); cover, tree and
wrap appear exactly once, trace at most once:

```
cover → tree → code (skeleton) → trace (optional) → code (real) → wrap
```

`slides[0]` is the cover, `slides[1]` is the tree, and the last slide is
the wrap-up.

Every scene may carry an optional `title` (short string shown in the
player). Scene objects below list their remaining fields.

## Beats

Scenes other than cover and wrap carry `beats`: the steps the reader (or
autoplay) advances through.

```json
{ "t": "step title", "b": "annotation body in plain words, 2–3 sentences",
  "ex": "optional example text, without any \"e.g.\" / 「例：」 prefix",
  "dur": 9000 }
```

| Field | Required | Notes |
|---|---|---|
| `t` | yes | String. Prose-HTML field. |
| `b` | yes | String. Prose-HTML field. Length is checked after stripping tags: over 110 characters (zh) or 30 words (en) warns. |
| `ex` | no | String. Prose-HTML field. Example text only — do not include the "e.g." / 「例：」 prefix; the template adds it. More than 3 examples in a deck warns. |
| `dur` | no | Integer, milliseconds. Overrides the computed autoplay duration for this beat (duration is otherwise base time + text length × per-language factor, divided by the speed rate). |

Code beats add `hl` (array of line ids **of the same scene**); trace beats
add `on` (array of record ids **of the same scene**). References to ids
from another scene are errors.

## cover

```json
{ "type": "cover", "title": "Cover",
  "heading": "one line naming the code (may contain <code>)",
  "intro": "what problem this code solves, 2–3 sentences",
  "points": [ { "t": "key point name", "d": "one-line explanation" } ] }
```

- `heading` (required), `intro` (required): prose-HTML fields.
- `points` (required): 1 to 3 items, each with required string fields
  `t` and `d` (both prose-HTML fields). Points only talk about the code.

## tree (locate)

```json
{ "type": "tree", "title": "Locate: …", "heading": "…",
  "lead": "one sentence saying what this change is",
  "rows": [ { "text": "├─ src/", "role": "optional role note",
              "target": true, "faint": true } ],
  "beats": [ beat, beat ] }
```

- `heading`, `lead` (both required): prose-HTML fields. A `lead` is at
  most **one sentence**; a longer lead warns.
- `rows` (required, non-empty): an abstracted pseudo directory tree —
  omit unrelated files, keep the sense of place. Each row requires
  `text` (plain-text field); `role` (optional plain text shown at the
  end of the row), `target` and `faint` (optional booleans) may follow.
  Exactly one row must have `target: true` — the file being taught.
- `beats` (required): exactly 2 beats — step 1 orients the reader,
  step 2 triggers the simulated click and lights the target row.
- The drawer content is generated from `rows`; do not write it separately.

## code — common fields

```json
{ "type": "code", "kind": "skeleton", "title": "…", "heading": "…",
  "lead": "…", "fileLabel": "file · skeleton/excerpt label",
  "language": "python", "beats": [ ] }
```

- `kind` is **required**: `"skeleton"` (a rewritten outline, may add
  comments) or `"real"` (an excerpt of real source, filled in by the
  builder — see below).
- `heading`, `lead`, `fileLabel`, `language` are all required.
  `heading` and `lead` are prose-HTML; `fileLabel` is plain text.
- `language` names the source language for the builder's built-in
  tokenizer: `python`, the JavaScript/TypeScript family (`javascript`,
  `typescript`, `js`, `ts`, `jsx`, `tsx`), `go`, or anything else for the
  generic fallback. Highlighting is produced by the builder's own
  deterministic tokenizer (classes `k` keyword, `s` string, `c` comment,
  `f` function, `n` number) — never write highlight markup yourself, and
  never write code as HTML.

### code — skeleton

```json
{ "type": "code", "kind": "skeleton", "title": "…", "heading": "…",
  "lead": "…", "fileLabel": "…", "language": "python",
  "lines": [
    { "id": "a1", "text": "def parse_duration(text):" },
    { "id": "a2", "text": "    total = 0  # running total, in seconds" },
    { "id": "a3", "elide": true, "text": "input validation" }
  ],
  "beats": [ { "hl": ["a1", "a2"], "t": "…", "b": "…" } ] }
```

- `lines` (required, non-empty): each line is `{ "id", "text" }` with
  **plain-text** code in `text`. A line with `"elide": true` is an
  elision row: its `text` is the elision note (a prose-HTML field saying
  what the omitted part does, in one line).
- Line `id`s share one global namespace with trace record ids and real
  elision ids: they must be unique across the whole deck and must not
  collide with the template's reserved ids (`stage`, `prog`, `drawer`,
  `drawerTitle`, `drawerTree`, `playBtn`, `prevBtn`, `nextBtn`,
  `spdSel`, `posLabel`, `curTitle`, `hdrTitle`, `hdrSub`, `hdrTag`,
  `themeBtn`, `cursorEl`, `treeTarget`).
- Skeleton comments say only what the code does, never why: the builder
  tokenizes each line and warns when a comment token contains a reason
  word (zh: 因为 / 为了 / 以免 / 避免 / 防止 / 所以; en: because,
  in order to, so that, to avoid, prevents).
- `beats` (required, non-empty): `hl` groups line ids into
  business-logic units — do not annotate line by line.

### code — real

```json
{ "type": "code", "kind": "real", "title": "…", "heading": "…",
  "lead": "…", "fileLabel": "…", "language": "python",
  "sourceFile": "src/parse.py",
  "sourceRev": "3486d41",
  "segments": [
    { "from": 3, "to": 3 },
    { "elide": "the unit table continues" },
    { "from": 8, "to": 20 }
  ],
  "beats": [ { "hl": ["L8", "L9"], "t": "…", "b": "…" } ] }
```

Real code is **never copied into the content**. The scene names where it
lives and which ranges to show; the builder reads it and fills in the
lines with their real line numbers.

- `sourceFile` (required): a path **relative** to the repository. An
  absolute path is an error. The builder resolves it against `--repo`;
  when `--repo` is not given, the default is the git root of the
  directory that holds the content file (or that directory itself when
  it is not inside a git repository), so the build gives the same result
  from any working directory.
- `sourceRev` (optional): a git revision (commit sha or branch name).
  When set, the builder reads the file with
  `git -C <repo> show <rev>:<sourceFile>`, so a deck about an old commit
  or a PR shows that version even after HEAD has moved. When omitted,
  the working-tree file is read. When the deck teaches a commit or PR,
  set `sourceRev`.
- `segments` (required, non-empty): an ordered list. Each segment is
  either a line range `{ "from": <int>, "to": <int> }` (1-based,
  inclusive) or an elision `{ "elide": "<note>" }`, where the note is a
  prose-HTML field saying what the omitted lines do. Ranges must be
  ascending, non-overlapping, and inside the file. A gap between two
  ranges with **no** elision segment between them is an error — every
  gap must be accounted for, including a jump between distant ranges.
- Beats highlight shown lines by line number: `"L<lineno>"` (for example
  `"L12"`), and elisions by their generated ids `"E1"`, `"E2"`, … in
  segment order. Both count as ids of this scene for the same-scene
  reference check, and the generated ids join the deck-wide id
  namespace.
- Real lines are shown exactly as they are in the source — do not edit
  them, add comments to them, or renumber them.

## trace

```json
{ "type": "trace", "title": "…", "heading": "…", "lead": "…",
  "stateName": "latest",
  "files": [ { "name": "file name · old/new", "src": "where the data comes from (mark illustrative data as such)",
               "records": [ { "id": "recA", "label": "Record A", "text": "record contents", "bad": true } ] } ],
  "beats": [ { "on": ["recA"], "state": "[ \"a1\" ]", "ret": "—", "t": "…", "b": "…" } ] }
```

- `heading`, `lead`, `stateName` are required. `heading` and `lead` are
  prose-HTML; `stateName` is plain text.
- `files` (required, non-empty): each file requires `name` (plain text)
  and `records`; `src` (optional plain text) says where the data comes
  from. Each record requires `id`, `label` and `text` (all plain text);
  `bad: true` marks a record that renders in the bad-record style once
  lit. Record ids join the deck-wide id namespace.
- `beats` (required, non-empty): `on` lists record ids of this scene and
  accumulates — once lit, a record stays lit. `state` and `ret`
  (optional plain-text strings) are the values of the state variable
  and the return value at the end of that step; write the intuitive
  text of the value (a list as `[ "a1" ]`), and use `"—"` when no value
  exists yet. The values must match a hand-traced run of the real code.

## wrap

```json
{ "type": "wrap", "title": "Wrap-up: …", "heading": "Summary",
  "essence": "the essence in one line (may contain <strong>) plus how callers use it",
  "quiz": { "q": "question", "choices": [ { "text": "option", "ok": true } ],
            "why": "neutral explanation" } }
```

- `heading` and `essence` are required prose-HTML fields.
- `quiz` is optional, at most one per deck. `q`, `choices` and `why`
  are required inside it; `choices` needs at least 2 items, each with
  `text` (prose-HTML) and `ok` (boolean), and **exactly one** choice
  with `ok: true` — otherwise the builder errors. `why` is a neutral
  explanation of the answer; it is shown whichever choice the reader
  picked, so it must not open with "Correct." or similar — the page
  shows the verdict separately, as text (✓ / ✗), not color alone.

## Field text kinds

Fields come in two kinds. Getting them wrong either breaks the page or
is a builder error.

### Plain-text fields

These are escaped in full by the builder/template — write raw text,
never markup:

- `header.sub`, `header.tag`, `drawerTitle`, scene `title`, `fileLabel`
- tree row `text` and `role`
- trace file `name` and `src`, record `label` and `text`
- beat `state` and `ret`
- skeleton and real code line text (the builder tokenizes and escapes
  code lines itself)

### Prose-HTML fields

These accept a small HTML allowlist and are rendered as HTML:

- `heading`, `intro`, cover point `t` / `d`, `lead`
- beat `t`, `b`, `ex`
- elision notes (skeleton elision line `text`, real segment `elide`)
- `essence`, quiz `q`, choice `text`, `why`

Rules:

- Allowed tags: `code`, `strong`, `em`, `b`, `br`, and `span` **only**
  with a `class` in `{k, s, c, f, n}` and no other attributes. No other
  tag and no other attribute is allowed; violations are builder errors.
- **`&`, `<` and `>` in prose must be escaped** as `&amp;`, `&lt;` and
  `&gt;`. A stray unescaped `<` — for example writing `List<String>`
  literally — is a builder error whose message names escaping; write
  `List&lt;String&gt;` instead.
- The built deck also carries a Content-Security-Policy with a SHA-256
  hash for each inline script, so injected markup cannot execute even
  if it somehow gets past the builder.

## Which fields the copy checks scan

The flow-narration check and the duplicate-fact check only scan copy
fields, never code or data:

- **Flow narration** (error/warning phrase lists per language, see
  SKILL.md §3.1): `heading`, `intro`, points, `lead`, beat `t`/`b`/`ex`,
  elision notes, tree row **roles**, `essence`, quiz fields. Never:
  code line text, tree row `text`, trace record text, `state`/`ret`,
  file names.
- **Duplicate facts**: body fields only — `lead`, beat `t`/`b`, elision
  notes, tree row roles. The cover, the wrap-up essence and the quiz
  are excluded: previewing and recapping is their job. Detection:
  zh — a shared substring of at least 12 characters containing at
  least 4 Han characters; en — a shared run of at least 7 words.

## Waivers

A flow-narration phrase can be legitimate when the code itself is about
that thing (a commit that adds a hover tooltip, a component that is a
drawer). Waive it at the top level:

```json
"waivers": [ { "phrase": "drawer", "reason": "the code under discussion implements a drawer component" } ]
```

- Each waiver requires `phrase` and a non-empty `reason`; a waiver
  without a reason is an error.
- A flow diagnostic whose phrase matches a waiver's `phrase` is
  suppressed and listed as `WAIVED` in the builder's summary instead of
  being reported as an error or warning.

## Embedded form (what the builder produces)

You never write this form; it is what ends up between the
`/*__CONTENT_BEGIN__*/` and `/*__CONTENT_END__*/` markers in the built
deck, with every `<` in the JSON escaped as `\u003c`:

- `schemaVersion`, `waivers`, and every scene's `sourceFile`,
  `sourceRev` and `segments` are stripped — a shared deck never leaks
  local paths or repository details.
- Code lines become `{ "id", "ln", "html" }`, where `html` is the
  builder-tokenized, escaped line. Skeleton line numbers are sequential
  strings (`"1"`, `"2"`, …); real line numbers are the true numbers
  from the source file.
- Elision lines become `{ "id", "ln": "⋯", "elide": true, "text" }`.
- Everything else (`lang`, `header` with `sub`/`tag`, `drawerTitle`,
  the scenes and their beats) is carried over as written.

## Hard constraints recap (details in SKILL.md §3)

- Say each fact once inside the body; write no flow narration; comments
  say what the code does, never why; annotate by business-logic unit,
  not line by line; ration examples to counterintuitive concepts; real
  code comes from the source by line range, with real line numbers.
