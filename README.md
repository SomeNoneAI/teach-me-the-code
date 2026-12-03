# Teach Me The Code

[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

An agent skill that teaches **real code** — a commit, a PR, or a passage you point at — as an interactive, slide-style deck: autoplay or step through it manually, with annotations pinned to the code itself.

The deck is code-first, not concept-first. It starts by locating the passage inside the change, strips it down to its skeleton, walks one concrete example through that skeleton, then layers the real-world complexity back on — until the reader can read the original code end to end.

> Status: early v1. The workflow, copy rules, template engine and builder/checker are in place and were exercised end-to-end on a real commit — see the published example deck at [`examples/find-my-session-codebuddy-cn/`](examples/find-my-session-codebuddy-cn/). Expect rough edges.

Each deck is written in the user's language (the content carries a `lang` field), and the deck UI ships in English and Chinese.

[中文说明](README.zh-CN.md)

## Why

Most code explainers work the other way around: they pick a concept and use code as an illustration. Readers finish the lesson still unable to read the actual function.

Teach Me The Code inverts that:

1. **Locate** — an abstracted directory tree shows where the target code sits in the change, and what the sibling changes are.
2. **Skeleton** — the real code stripped to its main mechanism: defensive checks, normalisation and logging removed, main path only.
3. **Trace** — one concrete set of data walks through the skeleton, with a live state panel, so the reader builds a mental model of the normal case.
4. **Real code, layered back** — the original code returns, but only the lines with teaching value are expanded; routine parts are elided. Each layer explains which lines it changes and why it has to exist.
5. **Wrap** — a one-sentence essence, how callers use it, and one self-check question that tests transfer, not recall.

## The deck

- PPT-style slides with **autoplay** (pause / speed control) and **manual stepping** (buttons and arrow keys)
- Code annotations that highlight a *group* of lines as one business-logic unit — never one annotation per line
- Directory tree that collapses into a left-edge drawer after the locate scene, which opens on hover or by clicking its handle
- Breathing halo around the lines that need attention *right now* (only the current step pulses)
- Light + dark themes (follows the system, manual toggle), Apple-style frosted-glass design
- One self-contained HTML file per deck — open it in any browser, no server, no dependencies

## Install

This repository is a skill. It follows the generic Agent Skills format; harness-specific notes will be added as they are tested. The skill needs a harness that can read files, run shell commands (Python 3.9 or later, git; Node optional, used only for the JavaScript syntax check) and write files in the user's project.

Install it by placing (or symlinking) this directory into your agent harness's skills folder, for example:

```bash
git clone https://github.com/SomeNoneAI/teach-me-the-code.git
# Claude Code:
mkdir -p ~/.claude/skills
ln -s "$PWD/teach-me-the-code" ~/.claude/skills/teach-me-the-code
# Other harnesses: follow their skill-loading convention and point them at this directory.
```

## Use

Ask your agent something like:

> Use teach-me-the-code to explain commit `<sha>` — the part that actually changed the behaviour.

The agent then:

1. Reads the real code and its immediate context (callers, constants, data formats). For a commit or PR, it reads the code at that revision and pins it as `sourceRev`.
2. Picks the one passage worth teaching.
3. Maps the rest of the change for the locate scene.
4. Strips the passage to its skeleton.
5. Organises the scenes: locate, skeleton, trace, core implementation, wrap-up.
6. Writes a **content JSON** (schema: [`references/content-schema.md`](references/content-schema.md)) inside your project (suggested: a `.teach-me-the-code/` folder, added to `.gitignore`) and runs the builder by the skill directory's absolute path, which checks the content and generates the deck:

```bash
python3 /path/to/teach-me-the-code/scripts/build_deck.py content.json -o deck-<slug>.html
# Check only, no output:
python3 /path/to/teach-me-the-code/scripts/build_deck.py content.json --check-only
```

Output: a single `deck-<slug>.html` file in your project — open it directly in any browser, no server needed.

## Checks, not vibes

Rules that can be checked mechanically are checked by `scripts/build_deck.py`, which **refuses to build** on errors. Warnings — for example suspected per-line annotation — do not block the build; they are flagged for human review.

- Structure: cover ≤ 3 key points, locate scene has exactly 2 beats and 1 target, all highlight references resolve, no duplicate ids
- Real code by line range: real code is read from the source by line range (optionally at a pinned revision via `git show`), so a deck always shows the code of the commit it teaches
- Flow narration: copy may describe the code only, never the deck's own UI or paging flow (hard words = error, soft words = warning)
- Duplicate facts, per-line-annotation suspicion, annotation length, reason-words inside skeleton comments, example rationing
- JavaScript syntax of the generated file (`node --check`)

The remaining checks are human/agent judgement and are listed as a checklist in [`SKILL.md`](SKILL.md) §4: factual sourcing, skeleton fidelity, hand-simulating the trace, and example worthiness.

Copy rules in one paragraph: say each fact once; code comments state only what a line *does*, annotations explain the business logic across multiple lines; examples are rationed to genuinely counter-intuitive points; no kicker subtitles; real code is reproduced verbatim with real line numbers.

## Repository layout

```
.
├── SKILL.md                  # The skill itself: workflow, scene sequence, copy rules, checklists
├── assets/
│   └── deck-template.html    # Template engine + player; agents never edit this
├── references/
│   └── content-schema.md     # The content JSON schema the agent fills in
└── scripts/
    └── build_deck.py         # Checker + builder: content JSON -> single-file deck HTML
```

## Roadmap

See [ROADMAP.md](ROADMAP.md) for the project's direction; urgent work is tracked in [TODOS.md](TODOS.md).

## Contributing

<!-- TODO: contribution guidelines. -->

Issues and PRs are welcome.

## License

[MIT](LICENSE)
