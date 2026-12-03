# ROADMAP

Direction-level work: new capabilities, refactors, polish, distribution and community. Defects to fix now are in [TODOS.md](TODOS.md). Version numbers are suggested groupings, not dated commitments. The `[S]`, `[M]` and `[L]` size tags mean the same as in TODOS.md.

Decisions that shape this roadmap (2026-12-03; details in the Decisions section of TODOS.md):

- The project targets a global audience: each deck is written in the user's language, and the UI ships in English and Chinese.
- The content schema may change incompatibly before the first release. Reading real code by line range and writing code as plain text moved from v0.2 into TODOS.md as T32 and T33.
- At runtime the builder uses the Python standard library only and supports Python 3.9 or later; Node stays optional. Development and CI may use pinned dev dependencies such as Playwright.
- The prototype deck, which teaches open-source code, is published as the first example.
- The skill launches as a generic Agent Skill at `SomeNoneAI/teach-me-the-code`, without harness-specific packaging.
- "Say each fact once" (§3.2) applies inside the body only; the cover, the wrap-up and the quiz may restate the body.

## Where the project stands (audit of 2026-12-03)

| Area | Current state | Gap |
|---|---|---|
| Core idea | A code-first order (locate → skeleton → trace → real code → wrap-up) backed by mechanical checks. Clearly positioned, and uncommon among similar tools | Small |
| Output | Works on the happy path and looks polished. The drawer cannot be opened, a missing field blanks the page, stepping back shows stale values, and autoplay is too fast | Medium |
| Trust in the checks | Many rules, but the most important one (verbatim real code) can be skipped, the word lists only work for Chinese, a false positive can deadlock a build, and the built-in demo breaks the rules itself | Large |
| Security | Content HTML is injected as is and can run scripts | Medium |
| Installability | No commits, no public repository, and no frontmatter in SKILL.md | Large |
| Engineering | No tests or CI. `check()` is one function with 49 branches (ruff PLR0912) that collects its results in module-level globals | Large |
| i18n and accessibility | Chinese-only UI. Comments in the light theme have a 2.9:1 contrast ratio. No reduced-motion or screen-reader support | Large |
| Docs and reach | A clearly structured bilingual README, but no screenshots, GIF, live demo, example decks or contributing guide | Large |
| Community | Not released yet | n/a |

Bottom line: the idea and the template's visuals are ready to show. Getting to "install it and it works" takes the 4 P0 items in TODOS.md, and getting to "the checks can be trusted" takes its P1 items. Getting to "popular" takes the v0.1 launch material below and the capabilities from v0.2 onward. The things that will drive adoption most are a live demo one click away, a few example decks on well-known open-source commits, a complete English experience, and a one-line install.

## v0.1: first public release

Prerequisite: every P0 and P1 item in TODOS.md is done. In addition:

- [ ] Put an autoplaying screen-capture GIF and a live demo link at the top of the README (GitHub Pages hosting the template demo and `examples/`). `[S]`
- [ ] Add 2 or 3 decks on real open-source commits to `examples/`, starting with the migrated prototype deck (T35) and covering different languages (for example Python, TypeScript and Go), written in English, plus at least one deck in Chinese. Each example credits the source repository, the commit and that project's license. Commit both the content JSON and the generated HTML. CI rebuilds them and fails on any difference, so the examples stay in step with the template. `[M]`
- [ ] Move the demo embedded in the template into a strict-JSON `examples/parse-duration/content.json`, and generate the template's demo from it so there is only one copy to maintain. Today the demo is a JS object literal with unquoted keys, so agents cannot copy it as valid JSON. `[S]`
- [ ] Add CONTRIBUTING.md (dev setup, running the checks, adding a check rule or a scene type), SECURITY.md (decks render untrusted code, so state the threat model and how to report issues), CHANGELOG.md, and issue and PR templates. `[S]`
- [ ] Adopt semantic versioning, git tags and GitHub Releases. Write the version into SKILL.md's `metadata.version` and into the output's `<meta name="generator">`, so any deck tells you which version produced it. `[S]`

## v0.2: more trustworthy checks and better diagnostics

- [ ] **Schema migrations**: `schemaVersion` ships in v0.1 (T33). After that, whenever the schema changes, the builder validates by version and offers a migration hint, or migrates old content automatically. `[S]`
- [ ] **JSON Schema as the single source of truth**: `references/content.schema.json` drives builder validation, the generated docs and editor completion (the content declares `$schema`). Replace the JS-style pseudo-syntax in `content-schema.md` with strict JSON. `[M]`
- [ ] **Machine-readable diagnostics**: `--format json`, where each diagnostic carries a stable code (such as `TMTC-E104`), a JSON path and the related SKILL.md section, so agents can fix problems automatically. `[S]`
- [ ] **Waivers with reasons**: a known false positive can be waived on the field it affects, with a required reason. The summary lists every waiver for human review. `[S]`
- [ ] **Better duplicate detection**: the current rule only catches identical runs of 12 or more characters, so a paraphrase slips through (every duplicate in the built-in demo is a paraphrase). Switch to sentence-level n-gram similarity, cover the body fields that are not checked today (tree-row roles, elision notes, examples, record sources), and support English. Compare body fields with each other only, since the cover, the wrap-up and the quiz may restate them. `[M]`
- [ ] **Builder refactor**: remove the module-level globals and have the checker return a list of diagnostics. Write one validation function per scene type, dispatched through a registry, and add type hints. The builder stays standard-library only and runnable as a single file. `[M]`
- [ ] **Upgrade old decks**: `build_deck.py --upgrade old-deck.html` extracts the embedded content and rebuilds it with the current template. Every deck carries its own copy of the engine, so this is the only way for old decks to receive template fixes. Needs the end marker from T34. `[S]`

## v0.3: teaching capabilities

- [ ] **Diff view**: the first question about a commit or PR is which lines changed, but code scenes today only show the code after the change. Add `kind: "diff"` with `+`, `-` and context markers, read from `git show <rev>` the same way real code is (T32). `[L]`
- [ ] **Multiple files and call chains**: SKILL.md §1 says the chosen passage is usually one function or one call chain, but a code scene maps to a single file. Support file tabs within one scene, or a chain of real-code scenes that each have their own `sourceFile`, and let the tree mark several targets. `[L]`
- [ ] **Richer trace panels**: the state today is a single string variable. Support several variables; step-by-step diffs of lists, tables and maps; a call stack; and a good-data path shown next to a bad-data path (§4 asks for hand-simulating bad data, but a trace can only mark a record as bad). `[L]`
- [ ] **Optional Pygments highlighting**: an explicit `--highlighter pygments` flag for languages the built-in tokenizer (T33) handles poorly. It stays off unless requested, so the same content still builds the same deck on every machine. `[S]`
- [ ] **Passage-selection helper**: a script that lists a commit's changed files and functions with added and removed line counts. It helps the agent with the locate and select steps of §1 and drafts the tree's `rows`. `[M]`

## v0.4: player experience and accessibility

- [ ] Click the progress bar to jump; deep-link a scene and step in the URL (such as `#4.2`) so that a reload keeps the position. `[S]`
- [ ] More shortcuts: Home, End, PageUp and PageDown (the last two are what presentation clickers send), F for fullscreen, and number keys to jump to a scene; swipe left and right on touch screens. `[S]`
- [ ] Print and PDF export with one page per step, for offline reading or pasting into documents. `[M]`
- [ ] Honor `prefers-reduced-motion`: turn off the breathing halo, the pulses, the slide transitions and the simulated cursor. Today these animations loop forever and cannot be turned off. `[S]`
- [ ] Screen readers: `aria-live` on the annotation area, `role="progressbar"` on the progress bar, and quiz results expressed in text, not color alone. `[S]`
- [ ] Mobile: `100dvh` instead of `100vh`, the drawer as a bottom sheet on narrow screens, and centered content on wide screens (at 1440px wide there is a large empty area to the right and below). `[M]`
- [ ] Template engine refactor: one render function per scene type, dispatched through a registry; text fields and HTML fields handled separately; every element lookup scoped to the current scene. The README's "more scene components" depends on this. `[M]`
- [ ] Size the line-number column by the widest line number: a 4-digit number squeezes out the gap before the code, and a 5-digit number overflows. `[S]`

## Quality

- [ ] **Skill evaluation set**: pick about 10 real commits from well-known open-source projects across languages, sizes and difficulty. Run the skill on several harnesses and score each deck against the SKILL.md §4 checklist. Rerun the set after every SKILL.md change so that a rule change cannot quietly make the output worse. For a skill, this is where quality actually gets measured. `[L]`
- [ ] Visual regression: Playwright screenshots of the example decks in both themes at three viewport sizes. `[M]`
- [ ] Keep the two READMEs in sync: CI compares the section structure of README.md and README.zh-CN.md, so one cannot change without the other. `[S]`

## Distribution and ecosystem

- [ ] **One-line install**: confirm that `npx skills add SomeNoneAI/teach-me-the-code` ([skills CLI](https://github.com/vercel-labs/skills)) works, and ship a Claude Code plugin marketplace manifest, `.claude-plugin/marketplace.json` ([docs](https://code.claude.com/docs/en/plugin-marketplaces)). `[S]`
- [ ] **Per-harness install notes**: launch names only the harnesses tested for T02. After launch, test the rest of Claude Code, Codex, Gemini CLI, Cursor, GitHub Copilot, Kiro and OpenCode, and document each one (the README already has a TODO for this). `[M]`
- [ ] **Repository layout**: the repository root is the skill directory, so a symlink install will also put future `tests/`, `examples/` and `.github/` folders into the user's skills directory. One option is to move the skill into `skills/teach-me-the-code/` and keep development files at the root. That keeps installs clean and leaves room for more skills in the same repository, at the cost of a longer install path and README changes. `[S]`
- [ ] **Hosting and sharing decks**: one command to publish a deck to GitHub Pages, and Open Graph tags plus a preview image in the output so that shared links render as cards. `[M]`
- [ ] **PR integration (long term)**: a GitHub Action that generates a deck when asked in a PR comment and attaches it to the PR for reviewers. `[L]`

## Community and outreach

- [ ] Add a comparison section to the README: how Teach Me The Code differs from tools such as CodeTour and DeepWiki, and from simply asking an agent to explain the code. Add an FAQ. `[S]`
- [ ] Prepare `good first issue` labels: most `[S]` items in TODOS.md and in this file qualify. `[S]`
- [ ] After release, submit the skill to Agent Skills awesome lists and skill directories, and post an introduction in English-language and Chinese-language communities, with the live demo link. `[S]`
