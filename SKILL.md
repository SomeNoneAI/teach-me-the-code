---
name: teach-me-the-code
description: "Teach real code — a commit, a PR, or a function the user points at — as a self-contained, interactive HTML deck that locates the passage, strips it to its skeleton, walks concrete data through it, then layers the real implementation back on, with annotations pinned to groups of code lines. Use when the user asks to explain / walk me through this commit, PR or function, teach me this code, show how this change works, or in Chinese: 讲解提交, 讲讲这段代码, 讲一下这个 PR, 带我读这段代码. Produces one content JSON plus one standalone HTML file built and checked by scripts/build_deck.py; it does not teach abstract concepts detached from the actual code."
license: MIT
compatibility: Python 3.9 or later, git; Node optional (JS syntax check only)
metadata:
  version: "0.1.0"
---

# Teach Me The Code

Teach a passage of real code — a commit, a PR, or a passage the user points at — as an interactive deck that can autoplay or be stepped through manually: the reader first locates the passage, then sees its skeleton, then walks one concrete set of data through it, and finally reads the core implementation, understanding the whole passage layer by layer. This skill teaches code only; it is not a general concept lecture.

The deliverable is one self-contained HTML file. All rendering is done by the template engine in `assets/deck-template.html`. The agent produces only a **content JSON** (schema: `references/content-schema.md`) and runs `scripts/build_deck.py`, which checks the content and generates the page. Do not write page structure, CSS, or player logic, and do not hand-edit the template.

Each deck is written in the user's language. The content carries a `lang` field (`"en"` or `"zh"`), and the template renders its UI strings in that language.

A worked example, migrated from the prototype deck, is published at [`examples/find-my-session-codebuddy-cn/`](examples/find-my-session-codebuddy-cn/). Several rules below cite it: it is the deck that keeps only 2 examples in the whole deck (see §3.6), and its trace scene is the one where replacing a whole table makes an element disappear (see §2, item 4).

## §0 Positioning and non-goals

- The subject is always **the real code itself**: first abstract the code into a skeleton and explain the mechanism, then layer the complexity back on. It is not "teach a concept and illustrate it with code".
- Teach one passage only. When a commit has several candidates, pick the passage with the most teaching value (the most intricate mechanism, or the one that best represents the change); the other changes are only located in the tree scene.
- Never invent code behaviour. Every claim in the deck must be traceable to a specific place in the real code; if a behaviour is uncertain, leave it out.
- Example data may be invented (for example, the input of a trace scene), but it must follow the code's real processing path, and the page must mark it as illustrative and say where it came from.

## §1 Workflow (six steps, in order)

1. **Read the real code.** After receiving a commit, PR, or file, read the target code and its immediate context end to end (callers, related constants, where the data formats come from). Do not start writing before finishing this read. When the deck teaches a commit or a PR, read the code **at that revision**, not at the current working tree: use `git show <rev>:<path>` (or an equivalent checkout of the target revision) to read the version being taught, and record that revision as `sourceRev` in every `kind: "real"` scene. The builder then reads the real code itself from the source by line range — optionally at the pinned `sourceRev` via `git show` — so the deck always shows the code of the commit it teaches, even after HEAD has moved on. You do not copy real code lines into the content JSON.
2. **Pick the passage.** Decide which passage to teach (usually one function or one call chain) and confirm it is worth teaching: it has a mechanism, a trade-off, or something counter-intuitive. Plain CRUD and pure wiring code are not worth a deck; say so honestly to the user.
3. **Locate.** Work out which files this change touched and what each one did, and abstract that into a pseudo directory tree: drop unrelated files and details, keep only what shows where the target code stands.
4. **Strip to the skeleton.** Reduce the target code to its main mechanism: remove exception handling, defensive checks, normalisation, logging, and the like, until what remains is "how this thing is done at its core". Write the skeleton as pseudocode or simplified real code, ideally a handful to a dozen or so lines.
5. **Organise the scenes.** Arrange the beats following the scene sequence in §2: locate → skeleton → trace one concrete scenario → core implementation → wrap up. Write every scene's beats under the copy rules in §3.
6. **Write the JSON and build.** Write the content as a standalone content JSON file and run the builder (see §5 for where the files go and how to invoke the script by its absolute path). The builder runs the mechanical checks in §4 first: on an error it refuses to build, and you must fix the content until it passes; review every warning by hand. Then work through the human checklist in §4 before delivering. If a check fails, change the JSON, not the template.

## §2 Scene sequence (fixed skeleton, trimmed as needed)

Scene order is fixed and enforced by the builder: cover → tree → code (skeleton) → trace → code (real) → wrap. The cover is first, the tree is second, the wrap-up is last, and there is exactly one of each.

1. **Cover (cover)**: the problem this code solves, named in one sentence, plus at most 3 "key point" cards. Cards cover points about the code itself only, never the deck's structure or flow.
2. **Tree (tree)**: a pseudo directory tree plus a simulated click. The first beat makes clear where each change sits and what role it plays; the second beat selects the target file and narrows down to the passage being taught. After this scene the tree collapses into a left-edge drawer that the reader can pull out again — that is template behaviour, and the copy must never describe it.
3. **Skeleton (code, `kind: "skeleton"`)**: skeleton code plus annotations. Annotations are organised by business-logic unit (see §3), usually 3–5 beats.
4. **Trace (trace)**: one concrete set of data walks through the skeleton, with the state panel changing step by step. Choose data that exposes the key point of the mechanism (for example, how replacing a whole table makes an element "disappear" — see the published example at [`examples/find-my-session-codebuddy-cn/`](examples/find-my-session-codebuddy-cn/)). At most one trace scene. If no suitable data exists, omit this scene, but then give a concrete numeric example inside a skeleton annotation.
5. **Core implementation (code, `kind: "real"`)**: return to the real code and **expand only the lines with teaching value**. Routine parts (locating a directory, reading a file, validating arguments, and other standard moves) are covered by a single `⋯` elision segment. Do not explain the whole function line by line by default — the larger the commit, the more selective you must be, because a full walkthrough burdens the reader. Expand everything only when every line of the function carries information and the total line count is small.
6. **Wrap-up (wrap)**: a one-sentence essence, how callers use the result, and one optional quiz question (at most one). The quiz must test transfer — whether the reader can still reason correctly in a changed situation — not recall of the original text.

## §3 Copy rules (all mandatory)

### 3.1 Describe the code only, never the presentation flow

Copy serves only to describe the code itself: what it does, why, and how the data flows. Never describe the deck's structure, paging, or UI mechanisms.

- English: ✗ "On this slide we look at the parser; the tree collapses into a drawer you can hover to reopen." ✗ "(Unimportant details omitted.)"
- Chinese: ✗「这一页看完，目录图会收成抽屉，悬浮可以拉出来再看。」✗「（省略了无关紧要的细节）」

The reader experiences the flow directly; do not narrate it in words. Quantitative boundary: each scene's lead is at most one sentence and states code facts only (for example, "The original function is 34 lines, and most of them handle errors." / 「原函数 34 行，大半在处理异常。」), with no words about the deck's structure. The builder enforces this with per-language flow-narration word lists (errors and warnings, scoped as described in §4, with waivers for legitimate uses); any hit must be fixed or explicitly waived.

### 3.2 Say each fact once — with a defined scope

Inside the **body** the rule is strict: leads, annotations, code comments, elision notes, tree-row roles, and trace steps must not repeat a fact that another body field already stated.

- English: ✗ the lead and an annotation both say "only one file holds the actual new logic".
- Chinese: ✗ 导语和批注都说「真正的新逻辑只有一个文件」。

Before writing each step, re-read what came before it. A trace step says what happens to the data; it does not re-explain a mechanism that an earlier annotation already explained.

Scope decided for this rule: the cover (heading, intro, cards), the wrap-up essence, and the quiz (question, choices, explanation) **may** restate facts from the body, because previewing and recapping is their job. The builder's duplicate check follows the same scope and does not pair body fields against the cover, the wrap-up, or the quiz.

### 3.3 Code comments and annotations have different jobs

In-code comments state only the **effect of the code** (what this line does: what it matches, what it computes, what it skips). They carry no business reasons and no origin stories. The source and initial value of every variable must be stated in a comment or in the code itself; no element may appear whose origin the reader cannot guess.

Skeleton comments must not contain reason words. The builder checks the comment tokens its tokenizer finds against a per-language list:

- English reason words: "because", "in order to", "so that", "to avoid", "prevents" — ✗ `# scan the table because entries may repeat`
- Chinese reason words: 因为 / 为了 / 以免 / 避免 / 防止 / 所以 — ✗ `# 扫全表，因为条目可能重复`

Annotations on the right side speak only at the **business-logic level**: what this passage means for the business, and why it has to be that way.

### 3.4 Annotate by business unit, never line by line

One annotation strings several lines of code together into one business-logic unit, and the highlight covers that whole group of lines. One annotation per line is the wrong shape.

### 3.5 Annotation language

Plain, concise, everyday language, no padding. Each annotation's body is 2–3 sentences at most.

### 3.6 Examples are rationed

Annotations get **no** example by default. Add one only when the concept itself is counter-intuitive and easy to skim past without one. Do not add an example to a point that is already easy to understand, and do not repeat the same kind of analogy: within one deck, a meaning such as "not found counts as absent" gets at most one analogy, and usually none. Keep the total number of examples in a deck in the low single digits (reference: the published example at [`examples/find-my-session-codebuddy-cn/`](examples/find-my-session-codebuddy-cn/) keeps only 2 in the whole deck).

Write the example text in the beat's `ex` field **without** any prefix: the template adds the localised prefix itself — "e.g." in English, 「例：」 in Chinese.

- English: `ex: "a 90-minute input becomes 5400 seconds"` (rendered as "e.g. a 90-minute input becomes 5400 seconds")
- Chinese: `ex: "查不到这个 id，就当它没归档"`（页面上渲染为「例：查不到这个 id，就当它没归档」）

### 3.7 No kickers

No small English kickers such as "LAYER 3 · …" appear on the page. There are proper headings only.

### 3.8 Real code is read from the source, unchanged

Real code in a core-implementation scene is never copied into the content JSON and never altered. The scene declares `kind: "real"`, a relative `sourceFile`, an optional `sourceRev`, and line-range segments; the builder reads those lines from the source (at `sourceRev` when set) and shows them with their real line numbers. Never add new comments to real code lines (existing comments stay); put anything you need to add in an annotation instead. When an existing comment and an annotation would be close in meaning, make the annotation cover the distinction and the whole, not repeat the comment. Skeleton code must be clearly marked as the skeleton version and must not pose as the original.

## §4 Checks (mechanical plus human — both are required)

**Checked mechanically by the builder** (`scripts/build_deck.py`; it refuses to build on errors):

- Schema validation: `schemaVersion` must be 1; `lang` is required; every scene's required fields and their types are validated per scene type, and every missing field is an error. `kind` is required on code scenes, and a `kind: "real"` scene without `sourceFile` or without any line-range segment is an error.
- Real code by line range (this replaces the old copied-line fidelity diff — real code is no longer copied, so it cannot differ from the source): segments must be ascending, non-overlapping, and inside the file, and a gap between two ranges with no elision segment between them is an error. `sourceFile` must be a relative path; with `sourceRev` set, the builder reads that revision via `git show`.
- Scene order and counts: cover → tree → code (skeleton) → trace (at most one) → code (real) → wrap, with cover, tree, and wrap exactly once each; the cover has at most 3 points; the tree scene has exactly 2 beats and exactly 1 target row; a quiz has exactly one correct choice.
- Brand: the forbidden brand string — a Chinese translation of the brand name — anywhere in the content is an error. The template hardcodes the brand heading; the content carries no title field.
- Id checks: skeleton line ids, record ids, and elision ids share one global namespace, must be unique, and must not collide with the template's reserved ids. Every beat's `hl` may reference only lines in its own scene, and every `on` only records in its own scene.
- Lead sentence check: a lead longer than one sentence is a warning.
- Scoped flow-narration check: the per-language error and warning lists are scanned only in prose fields (headings, intro, points, leads, beat text, elision notes, tree-row roles, essence, quiz) — never in code line text, tree-row text, trace record text, state/return values, or file names. A diagnostic whose phrase matches a `waivers` entry (each waiver must state a non-empty reason) is suppressed and reported as waived.
- Prose allowlist: prose fields may use only `code`, `strong`, `em`, `b`, `br`, and `span` with a highlight class (`k`, `s`, `c`, `f`, `n`) and no other attributes. Any other tag or attribute, or a stray unescaped `<` (for example in "List<String>"), is an error whose message names escaping (`&lt;`).
- Suspected duplicate phrasing, body fields only (see §3.2): a shared Chinese substring of at least 12 Han characters, or a shared English run of at least 7 words, is a warning.
- Per-line annotation suspicion: a code scene where more than half the beats highlight a single line is a warning. Annotation length is measured after stripping tags: over 110 characters in Chinese, or over 30 words in English, is a warning. Reason words in skeleton comments (see §3.3) are a warning.
- Example count: more than 3 examples in a deck is a warning.
- The JavaScript syntax of the assembled output (`node --check`, when Node is available), run on the in-memory output in both build and `--check-only` modes. The output file is written only after every check passes.

Warnings do not block the build; they are for human review. Errors do block it.

**Checked by a human** (the builder cannot check these; go through them one by one before delivering):

- [ ] Facts: every claim about code behaviour in the deck can be pointed to a line in the real code; file names and function names are correct.
- [ ] Skeleton fidelity: the skeleton corresponds to the real code's main path one to one, with no mechanism invented for the sake of the explanation; everything stripped away is accounted for in the core-implementation scene (expanded, or covered by an elision segment).
- [ ] Trace data: simulate it by hand (including the bad-data case); the state panel and the return value match a real run; the quiz answer is correct.
- [ ] Warnings: every warning the builder reports is either fixed, or kept with the reason stated in the delivery note.
- [ ] Examples: for each example, ask "would this concept be misunderstood without an example?" — if not, delete it (the builder can only count them; the judgement is human).

## §5 Template, builder, and data

- Template: `assets/deck-template.html`, which carries a complete built-in demo `CONTENT` in embedded form (its rendering is the demo itself). The content sits between the `/*__CONTENT_BEGIN__*/` and `/*__CONTENT_END__*/` markers, which is the region the builder injects into. Do not hand-edit the template or the generated HTML; every change goes back into the content JSON.
- Builder: `scripts/build_deck.py`. Invoke it by the skill directory's **absolute path**, so the command works from any working directory:

  ```bash
  python3 /absolute/path/to/teach-me-the-code/scripts/build_deck.py content.json -o deck-<slug>.html [--repo DIR] [--check-only]
  ```

  It runs the §4 mechanical checks first, then assembles the output, and writes the file only after all checks pass. `--repo` says where `sourceFile` paths resolve; by default it is the git root of the directory holding the content JSON, or that directory itself.
- Where files go: write the content JSON and the generated deck **inside the user's project**, never inside the skill's install directory. Suggest a `.teach-me-the-code/` folder in the user's project for both files, and remind the user to add `.teach-me-the-code/` to the project's `.gitignore`. After a full run, the skill directory must contain no new files.
- Telling the user how to open the result: give the user the deck's path in their project and say that it is a single self-contained HTML file they can open directly in any browser (for example by double-clicking it, or with `open <path>` on macOS / `xdg-open <path>` on Linux). No server is needed.
- Data fields: `references/content-schema.md`. Content is a standalone JSON file (strict JSON syntax: double quotes, no trailing commas). Code lines are plain text; the builder escapes them and adds the highlight spans (`k`, `s`, `c`, `f`, `n`) with its built-in tokenizer — content never carries code as HTML.
- Built into the template (do not change these behaviours; if the template or the builder has a bug, report it to the user instead of working around it): light and dark themes (following the system, with a manual toggle in the top-right corner), an Apple-style frosted-glass design, autoplay / manual stepping / keyboard / speed control, a height-limited code pane that scrolls the highlighted lines into view, the directory drawer, the simulated click, and the breathing halo around the currently focused group of lines (the pulse belongs to the current step only: records already walked in a trace scene stay statically lit, and only the newest step's record pulses).
- Brand: use the brand name **Teach Me The Code** everywhere in the product and the copy (including the page header title). A Chinese translation of the brand name must not appear anywhere.
- Output naming: `deck-<topic-slug>.html`, delivered as a single file that opens directly in a browser.
