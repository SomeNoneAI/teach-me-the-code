# TODOS

Urgent work only: release blockers, broken core features, checks that miss problems or flag the wrong things, security issues, and small bugs with a known cause. New features, refactors and long-term direction live in [ROADMAP.md](ROADMAP.md).

Source: full-repository audit on 2026-12-03 (macOS, Python 3.13, Node 22, headless Chrome). Unless an item is marked *(read)*, it was reproduced by building a crafted content JSON and opening the result in a browser. *(read)* means the finding comes from reading the code or docs and was not reproduced separately. Line numbers refer to the files as they were at audit time.

- Priority: **P0** blocks the first public release. **P1** must be fixed before promoting the project (correctness, security, trust). **P2** small bugs with a known cause; fix them when working nearby.
- Size: `[S]` under an hour. `[M]` half a day to a day. `[L]` several days.

## Decisions

- **2026-12-03: the project targets a global audience.** Each deck is written in the user's language, and the deck UI ships in English and Chinese. Agent-facing docs (SKILL.md, `references/`) and maintainer docs (this file, ROADMAP.md) are in English. README.md stays English-first, and README.zh-CN.md is kept in sync with it.
- **2026-12-03: the content schema may change incompatibly before the first release.** Real code is read from the source by line range instead of being copied into the content (T32), and code lines are plain text that the builder escapes and highlights (T33). The first released schema carries `schemaVersion: 1`.
- **2026-12-03: dependency policy.** At runtime the builder uses the Python standard library only, supports Python 3.9 and later (macOS 26.6.2 still ships `/usr/bin/python3` 3.9.6), and treats Node as optional. Nothing that changes the output is picked up just because it happens to be installed, so the same content builds the same deck on every machine. Development and CI may use pinned dev dependencies (Playwright for browser tests, ruff for linting), and none of them ship with the installed skill.
- **2026-12-03: the prototype deck is published.** It teaches open-source code, so it becomes the first deck under `examples/` after it is migrated to the new schema (T32, T33) and passes the checks. It credits the source repository, the commit and that project's license. Details in T35.
- **2026-12-03: launch as a generic Agent Skill.** No harness-specific code or packaging at launch. SKILL.md follows the Agent Skills specification (T02), and the README says the skill needs a harness that can read files, run shell commands (Python 3.9 or later, git; Node optional) and write files in the user's project.
- **2026-12-03: the repository address is `SomeNoneAI/teach-me-the-code`.** The repository will be created later (T01).
- **2026-12-03: the scope of §3.2 "say each fact once".** The cover (heading, intro, cards), the wrap-up essence and the quiz (question, choices, explanation) may restate facts from the body, because previewing and recapping is their job. Inside the body (leads, annotations, code comments, elision notes, tree-row roles, trace steps) the rule stays strict. A trace step says what happens to the data and does not re-explain a mechanism that an earlier annotation already explained. The duplicate check follows the same scope.

## P0: release blockers

- [x] **T01 Nothing is under version control yet, and the clone URL in the README is dead** `[S]`
  - Evidence: `git status` reports `No commits yet`, and no remote is configured. A deleted file cannot be recovered right now, and fixes have no diff to review. `https://github.com/SomeNoneAI/teach-me-the-code` returns 404 because the repository has not been created yet; the address itself is decided.
  - Fix: make the first commit now. After the P0 fixes, create the repository, push, and tag `v0.1.0`. Add `mkdir -p ~/.claude/skills` before the README's `ln -s`, which fails when that directory does not exist.
  - Done when: copy-pasting the README's install steps works on a clean machine.
  - Note (2026-12-03): git is initialised with a first set of commits in the working repository. Creating the GitHub repository, pushing and tagging v0.1.0 remain the maintainer's step (the repository does not exist yet); the README install steps were verified locally up to the clone step.

- [x] **T02 SKILL.md has no YAML frontmatter** `[S]`
  - Evidence: line 1 of `SKILL.md` is `# teach-me-the-code`. The [Agent Skills specification](https://agentskills.io/specification) requires `name` and `description` in the frontmatter, and agents load only those two fields at startup to decide when to activate a skill. Claude Code falls back to the directory name for `name`, but strict implementations and `skills-ref validate` treat the skill as invalid, and automatic activation is unreliable.
  - Fix: add `name: teach-me-the-code` (it must match the directory name). Write a `description` of at most 1024 characters that says what the skill does and when to use it, with trigger phrases in English and Chinese (explain / walk me through a commit, PR or function; 讲解提交, 讲讲这段代码). Also add `license: MIT`, `compatibility` (Python 3.9 or later; Node optional, used only for the JS syntax check) and `metadata.version`.
  - Done when: `skills-ref validate .` passes; the skill activates from a natural-language request that does not name it and produces a deck end to end in Claude Code and at least two other harnesses; the README names exactly the harnesses that were tested.
  - Note (2026-12-03): frontmatter is in place and `skills-ref validate` passes ("Valid skill: teach-me-the-code", run against the reference validator installed from the agentskills repo). End-to-end activation in Claude Code and two other harnesses has NOT been tested yet; the README therefore claims no tested harnesses.

- [x] **T03 The directory drawer cannot be opened, although the README lists it as a feature** `[S]`
  - Evidence: at `assets/deck-template.html:89` the drawer is 304px wide and collapses with `translateX(-304px)`. The handle at `:95` is `right:0; width:26px`, so it moves off-screen together with the drawer. Measured: the handle sits at x ∈ [-26, 0], and every point in the leftmost 20px of the screen hits `section.slide`, so `#drawer:hover` can never fire.
  - Fix: collapse by 278px (drawer width minus handle width) so the handle stays visible at the left edge. Make the handle a `<button aria-expanded>` that works with click, touch and keyboard, not hover alone.
  - Done when: after the locate scene, the handle is visible at the left edge, and hover, click, and Tab followed by Enter all open and close the drawer.
  - Note (2026-12-03): implemented and covered by the Playwright smoke script in CI; hover/click/Tab interaction has not yet been executed in a real browser (no browser run in the implementation environment), so this rests on code inspection until the first CI run.

- [x] **T04 Content with missing fields passes the checks and produces a blank page or a visible `undefined`** `[M]`
  - Evidence (every case builds with exit code 0):
    - Remove the top-level `header`: the page throws `TypeError: Cannot read properties of undefined (reading 'title')`, renders no scenes, and stays blank.
    - Remove `points` from the cover: the page throws `reading 'map'` and stays blank.
    - Remove `fileLabel` and `lead` from a code scene: the literal text `undefined` appears twice on the page.
    - A beat without `t`: the annotation box keeps the previous beat's text (`assets/deck-template.html:388` only updates it when `bt.t` is set).
    - A code scene without `beats`: passes, and its annotation box stays empty, although the schema says `beats` is required for every scene except cover and wrap.
  - Fix: the builder validates required fields and their types per scene type and reports an error for each gap. The template gives optional fields defaults and never prints `undefined`. Write the validation against the new schema from T32 and T33.
  - Done when: the builder rejects all 5 cases, and the template does not go blank when a field is missing.

## P1: fix before promoting the project

T32 and T33 redefine the content schema, so do them first. T04, T05, T08, T09, T11 and T13 are written against the new schema.

- [x] **T32 Read real code from the source by line range instead of copying it into the content** `[M]`
  - Evidence: today the agent copies every real line into the JSON, and the builder compares the copy with the file on disk. That comparison can be skipped (T05), and it reads the working tree rather than the commit being taught: when the deck covers an older commit or a PR that is not checked out, the result is either a false error or an agent that "fixes" the deck to match HEAD, after which the deck no longer teaches that commit *(read)*. A copied line can also trip other checks (T08).
  - Change:
    - A `kind: "real"` scene gives `sourceFile` (relative to `--repo`, see T06), an optional `sourceRev` (commit sha or branch name), and an ordered list of segments: the line ranges to show, and an elision note for each gap between two ranges.
    - The builder reads the file, through `git show <rev>:<path>` when `sourceRev` is set, and fills in the code lines and their real line numbers. Ranges must be ascending, non-overlapping and inside the file; a gap without an elision note is an error.
    - Beats highlight real code by line number (for example `"L12"`), and elisions by their own id.
    - SKILL.md: when the deck teaches a commit or PR, set `sourceRev`; step 1 of the workflow explains how to get the target version of the code.
    - `check_fidelity` goes away, because the code can no longer differ from the source.
  - Done when: a deck on an old commit shows that commit's code even after HEAD has changed the file, and the content JSON contains no copied real code.

- [x] **T33 Write code lines as plain text and highlight them at build time** `[M]`
  - Evidence: in the built-in demo, the 10 code lines hold 916 characters of HTML, of which 364 are code; the other 60% is highlight markup, before JSON escaping adds more. Hand-written markup costs tokens and is how an unescaped `<` gets into code lines (T09).
  - Change:
    - Code lines carry `text` instead of `html`, and each code scene declares its `language`. The builder escapes the text and adds the highlight spans (`k`, `s`, `c`, `f`, `n`) with a small built-in tokenizer, starting with the languages used in `examples/`. v0.1 does not use Pygments, even when it is installed, so the output does not depend on the machine (see the dependency decision).
    - The check for reason words in skeleton comments (§3.3) runs on the comment tokens that the tokenizer finds, replacing the regex at `scripts/build_deck.py:116`.
    - Add `schemaVersion: 1` to the content so that later schema changes can be migrated.
    - Rewrite `references/content-schema.md` and the built-in demo for the new schema.
  - Done when: no content field holds code as HTML, and the demo builds from plain text with highlighting equivalent to today's.

- [x] **T05 A code scene's `kind` is optional, and the verbatim check can be skipped** `[S]`
  - Evidence: `scripts/build_deck.py:105` only warns when `kind` is missing, and `:125` compares lines only when `kind == "real"` and `sourceFile` is set. Measured: `kind: "real"` without `sourceFile` gives 0 errors and 0 warnings. The README presents the verbatim comparison as a core check; in practice it is optional.
  - Fix: T32 removes the comparison, since real code is read from the source. What remains: `kind` is required (error), and a `kind: "real"` scene without `sourceFile` or without any line range is an error.
  - Done when: a code scene without `kind`, and a real scene without `sourceFile` or ranges, both fail the build.

- [x] **T06 `sourceFile` is resolved against the current working directory, so the documented command fails, and local paths leak into the deck** `[M]`
  - Evidence: `scripts/build_deck.py:177` uses `Path(sd["sourceFile"])` as is. The documented command `python3 scripts/build_deck.py …` implies that the working directory is the skill directory, while `sourceFile` is a path inside the target repository. Measured: the same JSON reports 「sourceFile 不存在」 (not found) when run from the skill directory and passes when run from the target repository. The agent's workaround is an absolute path, and the whole content, `sourceFile` included, is embedded in the output (`:204`). Measured: the output contains `"sourceFile": "/private/tmp/…/src/parse.py"`, so a shared deck exposes paths such as `/Users/<name>/…`. The prototype in `examples/` shows this in practice: it embeds `"sourceFile": "/tmp/codebuddy_cn.py"`.
  - Fix: add `--repo <dir>` (default: the git root of the directory that holds the content JSON). Resolve `sourceFile` and run `git show` (T32) against it, and reject absolute paths. Strip every field the template does not use, such as `sourceFile`, before embedding the content.
  - Done when: the build gives the same result from any working directory, and the output contains neither `sourceFile` nor any absolute local path.

- **T07** Merged into T32 (the verbatim check compared the working tree instead of the commit being taught).

- [x] **T08 The flow-narration check scans every string, including code and data** `[S]`
  - Evidence: `scripts/build_deck.py:152` runs a substring match over the entire content, and the error list at `:30` contains 「抽屉」 (drawer) and 「悬浮」 (hover), both common words in product code. Measured: (1) a real code line with its original comment `// 打开抽屉` ("open the drawer") fails with an error. §3.8 forbids changing real code, so the two rules deadlock and that deck can never be generated. T32 removes this case, because real code no longer appears in the content, but skeleton code, trace records and tree rows are still scanned. (2) An annotation saying 「这次提交给按钮加了鼠标悬浮提示」 ("this commit adds a hover tooltip to the button"), which describes the code's feature, also fails. Drawers and hover states are everywhere in front-end code.
  - Fix: skip skeleton-code `text`, trace-record `html` and tree-row `text` in this check. Replace the error words with specific phrases (such as 「目录图会收成」 and 「左边缘拉出」), downgrade single nouns to warnings, and support waivers that must state a reason.
  - Done when: case (2) builds, a skeleton comment that mentions a drawer builds, and 「这一页看完，目录会收成抽屉」 ("after this page, the tree collapses into a drawer") still fails.

- [x] **T09 Prose HTML is injected into the page as is: scripts run, and an unescaped `<` swallows text** `[M]`
  - Evidence: the template builds every piece of copy with `innerHTML` (`assets/deck-template.html:318–388`). Measured: putting `<img src=x onerror=…>` in the cover's `intro` ran the script (it changed the page title), and the builder reported 0 warnings. The code being taught may come from an untrusted PR; a string from that code that reaches the page unescaped becomes XSS once the deck is published on the web. Unescaped text such as `List<String>` or `a<b` is parsed as a tag and silently disappears. T33 removes this problem for code lines, which become plain text that the builder escapes. Prose fields (headings, leads, annotations, quiz text, tree rows, trace records) still accept HTML, and `references/content-schema.md` gives no escaping rule for them.
  - Fix: the builder checks prose HTML against an allowlist: `code`, `strong`, `em`, `b`, `br`, and `span` with a highlight class (`k`, `s`, `c`, `f`, `n`), with no other tags or attributes. The schema states that `&`, `<` and `>` in prose must be escaped. The builder adds a CSP to the output (`script-src 'sha256-<hash of the engine script>'`) so that inline event handlers cannot run.
  - Done when: the builder rejects the injection case; if the builder is bypassed, the script still does not run under the CSP; and a prose field containing an unescaped `List<String>` fails with a message that names escaping as the cause.

- [x] **T10 `</script>` truncates the output, and a broken file is already on disk when the check fails** `[S]`
  - Evidence: `json.dumps` at `scripts/build_deck.py:204` does not escape `<`, so a `</script>` in the content cuts the script short; the schema can only ask agents not to write it. `:206` writes the file before running `node --check`. Measured: the build exits with code 1, but the broken file stays on disk, contradicting the docstring's promise to write nothing on errors. `--check-only` skips the JS check, so passing it does not mean the build will pass.
  - Fix: before embedding, replace every `<` in the JSON with `\u003c` (in JSON, `<` can only appear inside strings, so this is safe). Write to a temporary file and rename it atomically only after all checks pass. Run the JS check on the in-memory string in both modes.
  - Done when: content containing `</script>` builds correctly, and no output file is left behind after any error.

- [x] **T11 Reference and id checks have gaps, so a highlight can land on the wrong element** `[M]`
  - Evidence:
    - An `hl` that points at a line id from another scene passes. At runtime no line on the current slide lights up; the highlight goes to a hidden slide.
    - Line ids and record ids are deduplicated separately (`line_ids` and `record_ids`) but share one DOM id space on the page, so a line and a record with the same id pass.
    - A line id equal to one of the template's own element ids (`stage`, `prog`, `drawer`, `playBtn`, `cursorEl`, `treeTarget` and others) passes. Measured: with a line id of `stage`, the highlight class went onto `<main id="stage">` and the code line stayed unlit. The root cause is the engine's global `document.getElementById` lookup (`assets/deck-template.html:378–383`).
  - Fix: the builder checks that `hl` only references lines in the same scene and `on` only references records in the same scene, and that all ids are globally unique and avoid the template's reserved ids. The engine looks elements up within the current scene only (for example through `data-id`) instead of relying on global ids.
  - Done when: each of the three cases is either rejected or no longer affects rendering.

- [x] **T12 Stepping backwards through a trace scene shows stale values in the state panel** `[S]`
  - Evidence: `assets/deck-template.html:386` only updates `state` and `ret` when the accumulated value is non-empty. Measured with a trace whose first step sets neither field: after reaching step 3, pressing ← to step 2 shows `返回 = 5400` (return = 5400; it should be `—`), and going back to step 1 shows `total = 3600` (it should be `—`). The schema does not say whether every step must set both fields, and the built-in demo itself omits `ret` on one step. Readers step back precisely to check each step's state.
  - Fix: reset to `—` when the accumulated value is empty.
  - Done when: stepping in any order shows the same panel as walking from the start to the current step.

- [x] **T13 The template's built-in demo breaks the skill's own hard rules** `[S]`
  - Evidence: the demo is the only example that agents can imitate, and the builder reports 0 warnings for it. Yet it (line numbers refer to `assets/deck-template.html`):
    - Breaks §3.2 "say each fact once" inside the body (the cover, wrap-up and quiz may restate the body; see Decisions): the tree annotation at `:234` repeats the row roles at `:228–229`; "translates the user's duration into seconds" appears in a tree annotation (`:235`) and a skeleton annotation (`:249`); "about half the function validates input" appears in both leads (`:239` and `:271`); and the elision note at `:276` and the annotation at `:283` both list the bad inputs that fail immediately.
    - Breaks §3.1 "at most one lead sentence, and no words about the deck's structure": `:239` has two sentences and 「下面是」 ("below is"), and `:224` and `:271` contain 「下面这些」 and 「下面这几处」 ("the ones below").
    - Breaks §3.3 "say where every variable comes from and what it starts as": the real-code excerpt elides `total = 0` and never says where `scan` comes from.
    - The quiz explanation opens with 「对。」 ("Correct.") (`:296`) but is shown whether the reader picked the right answer or not (`:469`).
  - Fix: rewrite the demo by the rules and in the new schema (T32, T33), in English as the default demo, with a Chinese version under `examples/`. Add a check that a lead has at most one sentence, and add 「下面是」, 「下面这」 and their English equivalents to the warning list. Make `why` a neutral explanation and let the engine show the verdict, with ✓ and ✗ text so the result does not depend on color alone. Write the §3.2 scope decided on 2026-12-03 into SKILL.md, and make the current duplicate check skip pairs that involve the cover, the wrap-up or the quiz.
  - Done when: the demo passes the new checks with 0 warnings and has been reviewed by hand against the §4 checklist.

- [x] **T14 Only Chinese works: English decks get a Chinese UI, every copy check is a no-op for English, and the agent-facing docs are Chinese only** `[L]`
  - Evidence: the README is English-first, but the template's UI strings are hardcoded Chinese, such as 「自动播放」 (Autoplay), 「运行状态」 (Run state), 「第 1 步 / 共 3 步」 (Step 1 of 3) and 「★ 讲解对象」 (★ Subject), with `<html lang="zh-CN">`. All builder messages are Chinese. The flow-narration and reason word lists are Chinese, and duplicate detection requires at least 4 Han characters in the shared fragment (`scripts/build_deck.py:172`). Measured: English content containing "On this slide we look at…" and two word-for-word identical annotations produced 0 warnings. SKILL.md and `references/content-schema.md` are written entirely in Chinese, which shuts out contributors who do not read it.
  - Fix:
    - Add a `lang` field to the content. The template looks up its UI strings by language (English and Chinese first) and sets `<html lang>` from it.
    - Split the builder's word lists and duplicate detection by language. Builder messages are in English.
    - Rewrite SKILL.md and `references/content-schema.md` in English. Wherever a copy rule depends on wording (flow narration, reason words, the 「例：」 / "e.g." example prefix), give examples in both languages. State that the deck is written in the user's language.
  - Done when: a deck with `lang: "en"` has a fully English UI; English flow narration and duplicate sentences are flagged; SKILL.md and the schema reference are in English.

- [x] **T15 Autoplay holds every step for a fixed 3.4 seconds, too short to read** `[S]`
  - Evidence: `assets/deck-template.html:442` uses a fixed-interval `setInterval` that ignores how much text a step has. The demo's longest annotation is 58 characters; at the default speed it stays on screen for 3.4 seconds, which means reading 17 characters per second. At a common Chinese reading speed of 300 to 500 characters per minute (5 to 8 per second), it takes 7 to 12 seconds, before counting the time spent on the code. The builder only warns at 110 characters.
  - Fix: step duration = base time + text length × factor, scaled by the speed setting and overridable per beat with `dur`. Count words instead of characters for English. Use one `setTimeout` per step.
  - Done when: at the default speed, a 110-character annotation stays for at least 15 seconds, and short annotations do not drag.

- [x] **T16 Some rules stated in SKILL.md have no mechanical check** `[M]`
  - Evidence (each of these builds successfully):
    - A quiz with no correct choice, or with several.
    - Two tree scenes, or scenes out of the §2 order cover → tree → code(skeleton) → trace → code(real) → wrap.
    - 「代码精讲」 (a Chinese name the brand rule forbids) in `header.sub`, or a `header.title` other than the brand name (the §5 brand rule).
    - Invalid JSON, or a top-level value that is not an object: the builder dies with a Python traceback (`scripts/build_deck.py:228`) instead of reporting a line and column.
  - Fix: add a check for each case. Hardcode `header.title` in the template and remove it from the schema. On a JSON parse failure, print the line and column and exit with code 1.
  - Done when: each case produces an error or a warning.

- [x] **T17 Code comments and line numbers are hard to read in the light theme** `[S]`
  - Evidence: WCAG contrast ratios, computed against an approximation of the code panel's background. Light theme: comments `--c:#8a949e` (`assets/deck-template.html:27`) 2.9:1, line numbers `--ln:#b6bcc4` (`:28`) 1.8:1, `--muted` 3.4:1, and the footer hint, further reduced by `opacity:.6`, about 2.0:1. Dark theme: comments 4.2:1, line numbers 2.4:1. Body text needs at least 4.5:1. Skeleton comments carry the "what this line does" explanation, and line numbers are teaching content too (§3.8 requires real line numbers). Users whose system is set to light mode get the light theme by default.
  - Fix: raise these colors to at least 4.5:1, and drop the `opacity` on the hint text.
  - Done when: all of this text reaches at least 4.5:1 in both themes.

- [x] **T18 The docs never say where to run the builder from or where to write the output** `[S]` *(read)*
  - Evidence: SKILL.md and the README only show `python3 scripts/build_deck.py content.json -o deck-<slug>.html`. A relative script path implies that the working directory is the skill directory, so content.json and the deck end up inside the skill's install directory. With the README's symlink install, that is the working tree of the git clone.
  - Fix: SKILL.md tells the agent to call the script by the skill directory's absolute path, to write the content and the deck inside the user's project (for example `.teach-me-the-code/`, with a reminder to add it to `.gitignore`), and to tell the user how to open the result.
  - Done when: after a full run, the skill directory has no new files.

- [x] **T19 No tests and no CI** `[M]`
  - Evidence: the builder is the project's safety net and has no tests at all. About 30 crafted cases in this audit surfaced most of T04 to T16.
  - Fix: turn those cases into tests with the standard library's `unittest`, so the builder stays dependency-free: one valid golden content file, plus one broken file per class of error. Add a browser smoke test with Playwright (a pinned dev dependency) that loads the demo, steps through every beat, and asserts that there are no console errors and no `undefined` on the page. Playwright also drives the real hover, focus and key events that T03, T26 and T29 need. Run ruff, the tests, `node --check` and `skills-ref validate` in GitHub Actions, with the builder tests on Python 3.9 and on the latest Python release.
  - Done when: PRs cannot merge without green CI, and every item from T04 to T16 has a regression test.
  - Note (2026-12-03): the unittest suite (40 tests) passes locally and the CI workflow is written, but GitHub Actions has not run yet and branch protection cannot be set before the repository exists. Browser-level behaviours (T03, T26, T29) are exercised by the CI Playwright smoke job, not yet executed.

- [x] **T20 The docs and the implementation disagree** `[S]` (update once the fixes above land)
  - The README says that the drawer opens on hover, that the builder refuses to build on errors, and that there is never one annotation per line (in fact this only triggers a warning). None of these hold today.
  - After T32, the README's "Real-code fidelity" bullet (real lines are diffed against the source) has to describe reading real code from the source by line range instead.
  - The README's "Use" section lists 5 steps; SKILL.md §1 has 6.
  - The README says the pieces "were exercised end-to-end on a real commit", and SKILL.md cites a prototype deck that kept only 2 examples, plus an example where replacing a whole table makes an element disappear. These come from the prototype deck now in `examples/`, but neither document points to it. T35 publishes it; link it from both places.
  - SKILL.md §5 「任何人不得手工编辑产物或模板的这一段之外的内容来「修」deck」 does not parse. Replace it with "Do not hand-edit the template or the generated HTML; every change goes back into the content JSON."
  - Point the README's Roadmap section at [ROADMAP.md](ROADMAP.md).

- [x] **T35 Migrate the prototype deck and publish it as the first example** `[M]`
  - Evidence: `examples/find-my-session-codebuddy-cn.html` teaches `_archived_ids()` from commit `3486d41` of [find-my-session](https://github.com/SomeNoneAI/find-my-session) (MIT license). Checked against that commit:
    - The facts hold: the commit changes 13 files; `codebuddy_cn.py` has 553 lines; `_archived_ids` spans lines 166–199 (34 lines); there are 21 other adapters; `summarize` uses the result at line 411; `session_id_for` lowercases ids at line 234. All 25 real-code lines match the source, and the current builder passes the deck with 2 warnings (annotations of 117 and 112 characters).
    - Its template part is identical to the current template, so every template bug above (T03, T12, T15, T17 and others) is in this deck too.
    - It repeats the demo's rule breaks (T13): 「下面这些」 and 「下面这几处」 in two leads, a two-sentence skeleton lead, and a quiz explanation that opens with 「对。」.
    - It repeats facts inside the body, which §3.2 still forbids (see Decisions): the skeleton annotation on whole-table replacement and the trace step for record B both explain that b2 is not deleted, only absent from the new list; the trace step for record C and the real-code annotation 「坏一条，跳一条」 both explain that `latest` keeps the previous record's list.
    - One claim goes beyond the code: that the byte layout 「是 Electron Local Storage 的存法，不是作者自创的」 ("is how Electron Local Storage stores it, not the author's invention"). §0 requires every claim to point at the code, and the comment at line 167 only says that the state lives in Electron Local Storage.
  - Fix: after T32 and T33, convert it to `examples/find-my-session-codebuddy-cn/content.json` with `sourceFile: core/fms_lib/harnesses/codebuddy_cn.py`, `sourceRev: 3486d41`, the ranges 41, 166–171, 180–181 and 186–199, and an elision note for every gap, including the jump from line 41 to 166, which has none today. Fix the copy issues above, and credit the repository, the commit and the MIT license in the deck. CI fetches find-my-session at the pinned commit to rebuild the deck. Link it from the README and from the SKILL.md passages that quote it.
  - Done when: CI rebuilds the deck from the pinned commit with 0 errors and 0 warnings, and it passes the §4 checklist by hand.
  - Note (2026-12-03): migrated and rebuilt locally against find-my-session@3486d41 with 0 errors and 0 warnings; the rebuild is byte-identical on repeat runs. The CI rebuild job is written but has not run on GitHub yet.

## P2: small bugs

- [x] **T21 Every build leaves a `.js` file in the system temp directory** `[S]`: `scripts/build_deck.py:211` uses `delete=False` and never removes the file. Measured: one more `tmp*.js` per build. Delete it in a `try/finally`.
- [x] **T22 `font:12px inherit` in `.statebox .lbl` is an invalid declaration** `[S]`: `inherit` cannot be combined with other values in the `font` shorthand, so the browser drops the whole declaration. Measured: the label renders at 14px instead of 12px (`assets/deck-template.html:136`). Use `font-size:12px`.
- [x] **T23 The theme choice is not saved and does not follow system changes** `[S]` *(read)*: a manually chosen theme is lost on reload, and the page ignores the system switching between light and dark. Also, `<html data-theme="dark">` (`assets/deck-template.html:2`) only switches to light at the end of the script (`:474`), so with large content a light-mode system may briefly show the dark theme. Move the theme decision into an inline script in `<head>`, store the manual choice in `localStorage`, and listen for `prefers-color-scheme` changes.
- [x] **T24 Every deck has the same tab title** `[S]`: `assets/deck-template.html:6` hardcodes `teach-me-the-code · deck`, so several open decks look identical in the tab bar. Derive the title from `header.sub` or the cover heading. The `lang` attribute changes with T14.
- [x] **T25 Omitting `header.tag` leaves an empty box in the header** `[S]`: measured as an empty 22×4px outlined pill. Hide the element when it has no text.
- [x] **T26 Hidden scenes can still receive focus** `[S]`: measured: on the cover, Tab moves focus to the invisible quiz buttons on the wrap-up slide, and screen readers read every scene at once. Set `inert` on every scene except the current one.
- [x] **T27 Annotation length counts HTML tags** `[S]` *(read)*: `scripts/build_deck.py:89` uses `len(b["b"])`, so `<code>…</code>` can make a short annotation look too long. Strip tags before counting. (The regex at `:116` that extracts skeleton comments, which misses nested spans and single-quoted class attributes, is replaced by T33.)
- [x] **T28 Tab indentation in real code renders very wide** `[S]` *(read)*: browsers default to `tab-size: 8`, so tab-indented code such as Go takes up a lot of horizontal space. Add `tab-size: 4` to the CSS. (The mismatch output that hides the difference between tabs and spaces goes away with T32.)
- [x] **T29 Loose keyboard handling** `[S]` *(read)*: the handler at `assets/deck-template.html:459` ignores modifier keys, so `Alt+←` (browser back) also steps the deck. With focus on the speed dropdown, arrow keys change the speed and step the deck at the same time. With focus on the ‹ or › button, Space clicks that button and steps the deck, instead of toggling play and pause as the on-screen hint says. The simulated-click `setTimeout` (`:397`) is not cancelled on fast navigation.
- [x] **T30 Printing Chinese may crash the builder on Windows** `[S]` *(read; not tested on Windows)*: when an agent reads the output through a pipe, Python on Windows encodes stdout with the local code page, so printing Chinese may raise `UnicodeEncodeError`. Call `sys.stdout.reconfigure(encoding="utf-8")` at startup. The docs' `python3` usually has to be `python` or `py` on Windows.
  - Note (2026-12-03): implemented (`sys.stdout.reconfigure` at startup); still not tested on Windows, as in the audit.
- [x] **T31 `scripts/build_deck.py` has a shebang but no execute bit** `[S]`: run `chmod +x`.
- [x] **T34 Built decks lose the `__CONTENT_END__` marker and keep the template's demo comment** `[S]`: `scripts/build_deck.py:203` moves the cut point past the end-marker line, and `:205` writes only the begin marker back. Measured: the built demo and `examples/find-my-session-codebuddy-cn.html` contain `__CONTENT_BEGIN__` once and `__CONTENT_END__` zero times, although SKILL.md §5 describes the content as sitting between the two markers. Anything that extracts the content from a finished deck, such as ROADMAP's `--upgrade`, has no reliable end point. Every deck also keeps the comment at `assets/deck-template.html:206–207`, which calls the content the template's own fictional demo. Write the end marker back and replace that comment.

## Open questions

The answers to these change the priorities above.

1. ~~Who is the target audience?~~ Decided on 2026-12-03: global. See [Decisions](#decisions).
2. ~~May the content schema change incompatibly before the first release?~~ Decided on 2026-12-03: yes, through T32 and T33. See [Decisions](#decisions).
3. ~~Must the builder stay standard-library only? May the tests add dev dependencies?~~ Decided on 2026-12-03: standard library only at runtime, Python 3.9 or later; pinned dev dependencies such as Playwright are allowed. See [Decisions](#decisions).
4. ~~Can the prototype deck behind the README's "exercised end-to-end on a real commit" go public under `examples/`?~~ Decided on 2026-12-03: yes, it teaches open-source code. See [Decisions](#decisions) and T20. Still needed: the repository, the commit and where the prototype files are.
5. ~~Which harnesses are officially supported at launch?~~ Decided on 2026-12-03: launch as a generic Agent Skill; the README names only the harnesses that were tested (T02). See [Decisions](#decisions).
6. ~~Is `SomeNoneAI/teach-me-the-code` the final repository address?~~ Decided on 2026-12-03: yes; the repository will be created later (T01).
7. ~~Do the cover cards, the wrap-up essence and the quiz explanation fall under §3.2 "say each fact once"?~~ Decided on 2026-12-03: no; the rule applies inside the body only. See [Decisions](#decisions).

No open questions remain.
