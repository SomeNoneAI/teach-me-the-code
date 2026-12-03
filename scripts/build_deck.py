#!/usr/bin/env python3
"""teach-me-the-code builder (schema v1).

Usage:
    python3 build_deck.py content.json -o deck.html [--repo DIR]
    python3 build_deck.py content.json --check-only [--repo DIR]

The agent supplies an author-form content JSON (schemaVersion 1, see
references/content-schema.md). This script validates it, expands
kind:"real" code scenes from their source files, tokenizes every code
line, splices the embedded form into assets/deck-template.html between
the __CONTENT_BEGIN__ / __CONTENT_END__ markers, and writes a single
self-contained HTML file.

On any ERROR nothing is written. WARNINGs (and WAIVED flow phrases) are
printed for human review. All messages are in English. Standard library
only; Python 3.9+. Node is optional and only used for a syntax check of
the assembled inline scripts.
"""
import argparse
import base64
import copy
import difflib
import hashlib
import html as html_lib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

SKILL_DIR = Path(__file__).resolve().parent.parent
TEMPLATE = SKILL_DIR / "assets" / "deck-template.html"

BRAND = "Teach Me The Code"
FORBIDDEN_BRAND = "代码精讲"

RESERVED_IDS = {
    "stage", "prog", "drawer", "drawerTitle", "drawerTree", "playBtn",
    "prevBtn", "nextBtn", "spdSel", "posLabel", "curTitle", "hdrTitle",
    "hdrSub", "hdrTag", "themeBtn", "cursorEl", "treeTarget",
}

# --- flow-narration phrase lists (per language) ---
FLOW_ERROR = {
    "zh": ["目录图会收成", "目录会收成抽屉", "收成抽屉", "左边缘拉出",
           "拉出来再看", "悬浮可拉出", "省略了无关紧要", "这一页看完"],
    "en": ["on this slide", "on this page", "in this deck",
           "the tree collapses into a drawer"],
}
FLOW_WARN = {
    "zh": ["这一页", "下一页", "上一页", "在本页", "下面是", "下面这",
           "抽屉", "悬浮"],
    "en": ["this slide", "this page", "next slide", "previous slide",
           "below is", "the ones below", "as shown below", "drawer",
           "hover to"],
}

# --- reason words for skeleton comments (per language) ---
WHY_WORDS = {
    "zh": ["因为", "为了", "以免", "避免", "防止", "所以"],
    "en": ["because", "in order to", "so that", "to avoid", "prevents"],
}

EX_WARN = 3            # more examples than this -> warning
NOTE_LEN_WARN_ZH = 110  # annotation body chars (zh) -> verbosity warning
NOTE_LEN_WARN_EN = 30   # annotation body words (en) -> verbosity warning
DUP_MIN_ZH = 12         # shared Han substring length -> duplicate warning
DUP_MIN_EN = 7          # shared word run length -> duplicate warning

PROSE_TAGS = {"code", "strong", "em", "b", "br", "span"}
SPAN_CLASSES = {"k", "s", "c", "f", "n"}

errors = []
warnings = []
waived = []


def err(msg):
    errors.append(msg)


def warn(msg):
    warnings.append(msg)


# ---------------------------------------------------------------- helpers

def is_str(v):
    return isinstance(v, str)


def is_bool(v):
    return isinstance(v, bool)


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def strip_tags(fragment):
    return html_lib.unescape(re.sub(r"<[^>]+>", "", fragment)).rstrip()


def walk_strings(node, path="content"):
    if isinstance(node, str):
        yield path, node
    elif isinstance(node, dict):
        for k, v in node.items():
            yield from walk_strings(v, "%s.%s" % (path, k))
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from walk_strings(v, "%s[%d]" % (path, i))


def req_str(obj, field, where):
    """Require obj[field] to be a string; return it or None."""
    if field not in obj or obj[field] is None:
        err("%s: missing required field '%s'" % (where, field))
        return None
    if not is_str(obj[field]):
        err("%s: field '%s' must be a string" % (where, field))
        return None
    return obj[field]


def opt_str(obj, field, where):
    if field in obj and obj[field] is not None and not is_str(obj[field]):
        err("%s: field '%s' must be a string" % (where, field))
        return None
    return obj.get(field)


def sentence_count(text, lang):
    plain = strip_tags(text)
    if lang == "zh":
        return len(re.findall(r"[。！？!?]", plain))
    return len(re.findall(r"[.!?]+(?=[\s\"'”’\)\]]|$)", plain))


# ---------------------------------------------------------------- tokenizer

PY_KEYWORDS = {
    "def", "return", "if", "elif", "else", "for", "while", "import",
    "from", "class", "None", "True", "False", "and", "or", "not", "in",
    "is", "try", "except", "finally", "with", "as", "lambda", "pass",
    "break", "continue", "raise", "yield", "async", "await", "global",
    "nonlocal", "del", "assert", "print",
}
JS_KEYWORDS = {
    "const", "let", "var", "function", "return", "if", "else", "for",
    "while", "do", "new", "class", "extends", "super", "import", "from",
    "export", "default", "async", "await", "try", "catch", "finally",
    "throw", "switch", "case", "break", "continue", "typeof",
    "instanceof", "in", "of", "this", "null", "undefined", "true",
    "false", "void", "delete", "yield", "static", "get", "set", "type",
    "interface", "enum", "implements", "readonly", "public", "private",
    "protected", "abstract", "as", "keyof", "namespace", "declare",
}
GO_KEYWORDS = {
    "func", "var", "const", "type", "struct", "interface", "map",
    "chan", "go", "defer", "return", "if", "else", "for", "range",
    "switch", "case", "default", "break", "continue", "import",
    "package", "select", "fallthrough", "nil", "true", "false", "iota",
    "string", "int", "int64", "float64", "bool", "byte", "rune",
    "error", "len", "make", "new", "append", "print", "println",
}

IDENT_RE = re.compile(r"[^\W\d_]\w*", re.UNICODE)
NUMBER_RE = re.compile(
    r"(0[xX][0-9a-fA-F_]+|0[bB][01_]+|0[oO][0-7_]+|"
    r"\d[\d_]*(?:\.\d[\d_]*)?(?:[eE][+-]?\d+)?)")


def lang_family(language):
    l = (language or "").strip().lower()
    if l in ("python", "py", "python3"):
        return "python"
    if l in ("javascript", "typescript", "js", "ts", "jsx", "tsx",
             "mjs", "cjs", "node"):
        return "js"
    if l in ("go", "golang"):
        return "go"
    return "generic"


def _scan_string(text, i, family):
    """Scan a string literal starting at or before index i.

    Returns (end_index, token_text) or None if no string starts here.
    Handles python prefixes (r/b/f/u) and triple quotes.
    """
    n = len(text)
    j = i
    raw = False
    if family == "python":
        m = re.match(r"[rRbBfFuU]{1,2}", text[j:])
        if m and j + m.end() < n and text[j + m.end()] in "\"'":
            prefix = m.group(0).lower()
            raw = "r" in prefix
            j = j + m.end()
    if j >= n or text[j] not in "\"'`":
        return None
    quote = text[j]
    if family == "go" and quote == "`":
        end = text.find("`", j + 1)
        end = n if end == -1 else end + 1
        return (end, text[i:end])
    if family == "python" and text[j:j + 3] in ('"""', "'''"):
        q3 = text[j:j + 3]
        end = text.find(q3, j + 3)
        end = n if end == -1 else end + 3
        return (end, text[i:end])
    k = j + 1
    while k < n:
        ch = text[k]
        if ch == "\\" and not raw:
            k += 2
            continue
        if ch == quote:
            k += 1
            break
        k += 1
    return (k, text[i:k])


def tokenize_line(text, language):
    """Tokenize one plain-text code line.

    Returns (html, comments): html is escaped text with highlight spans
    (classes k/s/c/f/n); comments is the list of comment token texts
    found on the line. Deterministic, built-in, stdlib only.
    """
    family = lang_family(language)
    keywords = {"python": PY_KEYWORDS, "js": JS_KEYWORDS,
                "go": GO_KEYWORDS}.get(family, set())
    out = []       # (cls or None, chunk)
    comments = []
    i = 0
    n = len(text)
    next_ident_is_func = False
    while i < n:
        ch = text[i]
        # --- comments ---
        comment = None
        if family in ("python", "generic") and ch == "#":
            comment = text[i:]
        elif family in ("js", "go", "generic") and text.startswith("//", i):
            comment = text[i:]
        elif family in ("js", "go", "generic") and text.startswith("/*", i):
            end = text.find("*/", i + 2)
            comment = text[i:] if end == -1 else text[i:end + 2]
        if comment is not None:
            out.append(("c", comment))
            comments.append(comment)
            i += len(comment)
            continue
        if family == "generic":
            # Generic fallback: no spans except comments.
            j = i
            while j < n:
                if text[j] == "#":
                    break
                if text.startswith("//", j) or text.startswith("/*", j):
                    break
                j += 1
            out.append((None, text[i:j]))
            i = j
            continue
        # --- strings ---
        scanned = _scan_string(text, i, family)
        if scanned is not None:
            end, tok = scanned
            out.append(("s", tok))
            i = end
            next_ident_is_func = False
            continue
        # --- numbers ---
        if ch.isdigit():
            m = NUMBER_RE.match(text, i)
            if m:
                out.append(("n", m.group(0)))
                i = m.end()
                next_ident_is_func = False
                continue
        # --- identifiers / keywords ---
        m = IDENT_RE.match(text, i)
        if m:
            word = m.group(0)
            end = m.end()
            if word in keywords:
                out.append(("k", word))
                next_ident_is_func = word in (
                    "def", "class", "func", "function")
            elif next_ident_is_func:
                out.append(("f", word))
                next_ident_is_func = False
            else:
                k = end
                while k < n and text[k] in " \t":
                    k += 1
                if k < n and text[k] == "(":
                    out.append(("f", word))
                else:
                    out.append((None, word))
            i = end
            continue
        # --- anything else: plain ---
        out.append((None, ch))
        if not ch.isspace():
            next_ident_is_func = False
        i += 1
    parts = []
    for cls, chunk in out:
        esc = html_lib.escape(chunk, quote=False)
        if cls:
            parts.append('<span class="%s">%s</span>' % (cls, esc))
        else:
            parts.append(esc)
    return "".join(parts), comments


# ---------------------------------------------------------------- prose HTML

TAG_RE = re.compile(
    r"<(/?)([A-Za-z][A-Za-z0-9]*)((?:\s+[A-Za-z-]+(?:\s*=\s*(?:\"[^\"]*\"|'[^']*'))?)*)\s*(/?)>")
SPAN_ATTR_RE = re.compile(
    r"^\s+class\s*=\s*(?:\"([^\"]*)\"|'([^']*)')\s*$")
ENTITY_RE = re.compile(r"&(lt|gt|amp|quot|apos|#\d+|#x[0-9a-fA-F]+);")

ESCAPE_HINT = ("escape '<' as &lt;, '>' as &gt; and '&' as &amp; "
               "in prose")


def check_prose(value, label):
    """Validate a prose-HTML field against the tag allowlist."""
    if not is_str(value):
        return
    # bare '&' that does not start a valid entity
    for m in re.finditer(r"&", value):
        if not ENTITY_RE.match(value, m.start()):
            err("%s: unescaped '&' in prose; %s" % (label, ESCAPE_HINT))
            break
    stack = []
    pos = 0
    while True:
        lt = value.find("<", pos)
        if lt == -1:
            break
        m = TAG_RE.match(value, lt)
        if not m:
            err("%s: stray unescaped '<' in prose (not a valid allowed "
                "tag); %s" % (label, ESCAPE_HINT))
            return
        closing, name, attrs, selfclose = (
            m.group(1), m.group(2).lower(), m.group(3), m.group(4))
        if name not in PROSE_TAGS:
            err("%s: tag <%s> is not allowed in prose (allowed: code, "
                "strong, em, b, br, span with a highlight class); %s"
                % (label, name, ESCAPE_HINT))
            return
        if name == "span":
            if closing:
                pass
            else:
                am = SPAN_ATTR_RE.match(attrs or "")
                cls = None
                if am:
                    cls = am.group(1) if am.group(1) is not None else am.group(2)
                if cls not in SPAN_CLASSES:
                    err("%s: <span> in prose may only carry class in "
                        "{k, s, c, f, n} and no other attributes; %s"
                        % (label, ESCAPE_HINT))
                    return
        elif attrs and attrs.strip():
            err("%s: tag <%s> in prose may not carry attributes; %s"
                % (label, name, ESCAPE_HINT))
            return
        if name == "br":
            pass  # void element
        elif closing:
            if not stack or stack[-1] != name:
                err("%s: closing tag </%s> in prose does not match the "
                    "open tags; %s" % (label, name, ESCAPE_HINT))
                return
            stack.pop()
        elif not selfclose:
            stack.append(name)
        pos = m.end()
    if stack:
        err("%s: unclosed tag <%s> in prose; %s"
            % (label, stack[-1], ESCAPE_HINT))


# ---------------------------------------------------------------- checks

class Ctx(object):
    def __init__(self, content, lang, content_path, repo_arg):
        self.content = content
        self.lang = lang
        self.content_path = content_path
        self.repo_arg = repo_arg
        self.repo = None  # resolved lazily
        self.global_ids = {}   # id -> where
        self.flow_fields = []  # (label, text)
        self.body_fields = []  # (label, text) duplicate scope: body only
        self.prose_fields = []  # (label, text)
        self.ex_count = 0
        self.expanded = {}     # slide index -> embedded lines for real scenes

    def register_id(self, lid, where):
        if lid in RESERVED_IDS:
            err("%s: id %r is a reserved template id" % (where, lid))
        if lid in self.global_ids:
            err("%s: id %r is already used at %s; line, record and "
                "elision ids share one global namespace"
                % (where, lid, self.global_ids[lid]))
        else:
            self.global_ids[lid] = where


def resolve_repo(ctx):
    if ctx.repo is not None:
        return ctx.repo
    if ctx.repo_arg:
        repo = Path(ctx.repo_arg)
        if not repo.is_dir():
            err("--repo directory does not exist: %s" % ctx.repo_arg)
            ctx.repo = repo
            return repo
        ctx.repo = repo.resolve()
        return ctx.repo
    content_dir = ctx.content_path.resolve().parent
    try:
        r = subprocess.run(
            ["git", "-C", str(content_dir), "rev-parse",
             "--show-toplevel"],
            capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            ctx.repo = Path(r.stdout.strip())
            return ctx.repo
    except Exception:
        pass
    ctx.repo = content_dir
    return ctx.repo


def read_source(ctx, sd, where):
    """Return the source lines for a kind:'real' scene, or None."""
    source_file = sd.get("sourceFile")
    if not is_str(source_file) or not source_file:
        return None
    repo = resolve_repo(ctx)
    rev = sd.get("sourceRev")
    if rev is not None:
        if not is_str(rev) or not rev or rev.startswith("-"):
            err("%s: sourceRev must be a non-empty git revision string"
                % where)
            return None
        try:
            r = subprocess.run(
                ["git", "-C", str(repo), "show",
                 "%s:%s" % (rev, source_file)],
                capture_output=True)
        except Exception as exc:
            err("%s: could not run git show for sourceRev %r: %s"
                % (where, rev, exc))
            return None
        if r.returncode != 0:
            detail = r.stderr.decode("utf-8", "replace").strip()
            err("%s: git show %s:%s failed: %s"
                % (where, rev, source_file, detail))
            return None
        return r.stdout.decode("utf-8", "replace").splitlines()
    path = repo / source_file
    if not path.is_file():
        err("%s: sourceFile not found under repo %s: %s"
            % (where, repo, source_file))
        return None
    return path.read_text(encoding="utf-8", errors="replace").splitlines()


def check_beat(ctx, beat, where, scene_ids=None, ref_field=None):
    if not isinstance(beat, dict):
        err("%s: beat must be an object" % where)
        return
    for f in ("t", "b"):
        req_str(beat, f, where)
        v = beat.get(f)
        if is_str(v):
            ctx.flow_fields.append(("%s.%s" % (where, f), v))
            ctx.prose_fields.append(("%s.%s" % (where, f), v))
            ctx.body_fields.append(("%s.%s" % (where, f), v))
    ex = opt_str(beat, "ex", where)
    if is_str(ex):
        ctx.ex_count += 1
        ctx.flow_fields.append(("%s.ex" % where, ex))
        ctx.prose_fields.append(("%s.ex" % where, ex))
    if "dur" in beat and beat["dur"] is not None and not is_int(beat["dur"]):
        err("%s: field 'dur' must be an integer (milliseconds)" % where)
    # annotation length, tags stripped (T27)
    b = beat.get("b")
    if is_str(b):
        plain = strip_tags(b)
        if ctx.lang == "zh":
            if len(plain) > NOTE_LEN_WARN_ZH:
                warn("%s: annotation body is %d characters, which is "
                     "long; consider trimming it" % (where, len(plain)))
        else:
            words = len(plain.split())
            if words > NOTE_LEN_WARN_EN:
                warn("%s: annotation body is %d words, which is long; "
                     "consider trimming it" % (where, words))
    # same-scene reference checks (T11)
    if ref_field and scene_ids is not None:
        refs = beat.get(ref_field)
        if refs is not None:
            if not isinstance(refs, list) or not all(
                    is_str(r) for r in refs):
                err("%s: field '%s' must be an array of id strings"
                    % (where, ref_field))
            else:
                for ref in refs:
                    if ref not in scene_ids:
                        err("%s: %s references id %r, which is not part "
                            "of this scene; references must stay within "
                            "the same scene" % (where, ref_field, ref))


def check_cover(ctx, sd, where):
    req_str(sd, "heading", where)
    req_str(sd, "intro", where)
    for f in ("heading", "intro"):
        v = sd.get(f)
        if is_str(v):
            ctx.flow_fields.append(("%s.%s" % (where, f), v))
            ctx.prose_fields.append(("%s.%s" % (where, f), v))
    points = sd.get("points")
    if points is None:
        err("%s: missing required field 'points'" % where)
        return
    if not isinstance(points, list):
        err("%s: field 'points' must be an array" % where)
        return
    if not (1 <= len(points) <= 3):
        err("%s: cover must have between 1 and 3 points, found %d"
            % (where, len(points)))
    for pi, p in enumerate(points):
        pw = "%s.points[%d]" % (where, pi)
        if not isinstance(p, dict):
            err("%s: point must be an object" % pw)
            continue
        for f in ("t", "d"):
            req_str(p, f, pw)
            v = p.get(f)
            if is_str(v):
                ctx.flow_fields.append(("%s.%s" % (pw, f), v))
                ctx.prose_fields.append(("%s.%s" % (pw, f), v))


def check_lead(ctx, sd, where):
    lead = req_str(sd, "lead", where)
    if is_str(lead):
        ctx.flow_fields.append(("%s.lead" % where, lead))
        ctx.prose_fields.append(("%s.lead" % where, lead))
        ctx.body_fields.append(("%s.lead" % where, lead))
        if sentence_count(lead, ctx.lang) > 1:
            warn("%s: lead has more than one sentence; keep the lead "
                 "to a single sentence" % where)
    heading = sd.get("heading")
    if is_str(heading):
        ctx.flow_fields.append(("%s.heading" % where, heading))
        ctx.prose_fields.append(("%s.heading" % where, heading))


def check_tree(ctx, sd, where):
    req_str(sd, "heading", where)
    check_lead(ctx, sd, where)
    rows = sd.get("rows")
    if rows is None:
        err("%s: missing required field 'rows'" % where)
        rows = []
    if not isinstance(rows, list):
        err("%s: field 'rows' must be an array" % where)
        rows = []
    if isinstance(rows, list) and not rows:
        err("%s: field 'rows' must be non-empty" % where)
    targets = 0
    for ri, row in enumerate(rows if isinstance(rows, list) else []):
        rw = "%s.rows[%d]" % (where, ri)
        if not isinstance(row, dict):
            err("%s: row must be an object" % rw)
            continue
        req_str(row, "text", rw)
        role = opt_str(row, "role", rw)
        if is_str(role):
            ctx.flow_fields.append(("%s.role" % rw, role))
            ctx.body_fields.append(("%s.role" % rw, role))
        for f in ("target", "faint"):
            if f in row and row[f] is not None and not is_bool(row[f]):
                err("%s: field '%s' must be a boolean" % (rw, f))
        if row.get("target") is True:
            targets += 1
    if isinstance(rows, list) and rows and targets != 1:
        err("%s: tree must have exactly one row with target:true, "
            "found %d" % (where, targets))
    beats = sd.get("beats")
    if beats is None:
        err("%s: missing required field 'beats'" % where)
        return
    if not isinstance(beats, list):
        err("%s: field 'beats' must be an array" % where)
        return
    if len(beats) != 2:
        err("%s: tree scene must have exactly 2 beats, found %d"
            % (where, len(beats)))
    for bi, b in enumerate(beats):
        check_beat(ctx, b, "%s.beats[%d]" % (where, bi))


def check_skeleton(ctx, sd, where):
    req_str(sd, "heading", where)
    check_lead(ctx, sd, where)
    req_str(sd, "fileLabel", where)
    language = req_str(sd, "language", where)
    lines = sd.get("lines")
    if lines is None:
        err("%s: missing required field 'lines'" % where)
        lines = []
    if not isinstance(lines, list):
        err("%s: field 'lines' must be an array" % where)
        lines = []
    if isinstance(lines, list) and not lines:
        err("%s: field 'lines' must be non-empty" % where)
    scene_ids = set()
    for li, ln in enumerate(lines if isinstance(lines, list) else []):
        lw = "%s.lines[%d]" % (where, li)
        if not isinstance(ln, dict):
            err("%s: line must be an object" % lw)
            continue
        lid = req_str(ln, "id", lw)
        text = req_str(ln, "text", lw)
        if "elide" in ln and ln["elide"] is not None and not is_bool(ln["elide"]):
            err("%s: field 'elide' must be a boolean" % lw)
        if is_str(lid):
            scene_ids.add(lid)
            ctx.register_id(lid, lw)
        if is_str(text):
            if ln.get("elide") is True:
                # elision note: prose, scanned like other body copy
                ctx.flow_fields.append(("%s.text" % lw, text))
                ctx.prose_fields.append(("%s.text" % lw, text))
                ctx.body_fields.append(("%s.text" % lw, text))
            else:
                # skeleton comment reason-word check on tokenizer tokens
                _html, comments = tokenize_line(text, language or "")
                for cmt in comments:
                    hit = _why_hit(cmt, ctx.lang)
                    if hit:
                        warn("%s line %s: skeleton comment appears to "
                             "state a reason (contains %r); comments "
                             "should only say what the code does"
                             % (where, lid, hit))
                        break
    beats = sd.get("beats")
    if beats is None:
        err("%s: missing required field 'beats'" % where)
        return scene_ids
    if not isinstance(beats, list):
        err("%s: field 'beats' must be an array" % where)
        return scene_ids
    if not beats:
        err("%s: field 'beats' must be non-empty" % where)
    for bi, b in enumerate(beats):
        check_beat(ctx, b, "%s.beats[%d]" % (where, bi),
                   scene_ids=scene_ids, ref_field="hl")
    single = sum(1 for b in beats
                 if isinstance(b, dict)
                 and isinstance(b.get("hl"), list) and len(b["hl"]) == 1)
    if len(beats) >= 3 and single > len(beats) / 2:
        warn("%s: %d of %d beats highlight a single line; annotations "
             "should group lines into business-logic units, not go "
             "line by line" % (where, single, len(beats)))
    return scene_ids


def _why_hit(comment_text, lang):
    words = WHY_WORDS.get(lang, [])
    if lang == "en":
        low = " " + comment_text.lower() + " "
        for w in words:
            if " " in w:
                if w in low:
                    return w
            elif re.search(r"\b%s\b" % re.escape(w), low):
                return w
        return None
    for w in words:
        if w in comment_text:
            return w
    return None


def check_real(ctx, sd, where, slide_index):
    req_str(sd, "heading", where)
    check_lead(ctx, sd, where)
    req_str(sd, "fileLabel", where)
    language = req_str(sd, "language", where)
    # sourceFile (T05/T06)
    source_file = sd.get("sourceFile")
    if source_file is None:
        err("%s: kind 'real' requires field 'sourceFile'" % where)
    elif not is_str(source_file) or not source_file:
        err("%s: field 'sourceFile' must be a non-empty string" % where)
    elif Path(source_file).is_absolute() or re.match(
            r"^[A-Za-z]:[\\/]", source_file):
        err("%s: sourceFile must be a relative path, got %r"
            % (where, source_file))
    if "sourceRev" in sd and sd["sourceRev"] is not None and (
            not is_str(sd["sourceRev"]) or not sd["sourceRev"]):
        err("%s: field 'sourceRev' must be a non-empty string" % where)
    segments = sd.get("segments")
    if segments is None:
        err("%s: kind 'real' requires field 'segments'" % where)
        segments = []
    if not isinstance(segments, list):
        err("%s: field 'segments' must be an array" % where)
        segments = []
    if isinstance(segments, list) and not segments:
        err("%s: field 'segments' must be non-empty" % where)
    # validate segment shapes first
    parsed = []  # ("range", frm, to) | ("elide", note)
    shape_ok = True
    for gi, seg in enumerate(segments if isinstance(segments, list) else []):
        gw = "%s.segments[%d]" % (where, gi)
        if not isinstance(seg, dict):
            err("%s: segment must be an object" % gw)
            shape_ok = False
            continue
        has_range = "from" in seg or "to" in seg
        has_elide = "elide" in seg
        if has_range and has_elide:
            err("%s: segment must be either a line range or an "
                "elision, not both" % gw)
            shape_ok = False
            continue
        if has_elide:
            note = seg.get("elide")
            if not is_str(note) or not note:
                err("%s: elision segment needs a non-empty 'elide' "
                    "note string" % gw)
                shape_ok = False
                continue
            parsed.append(("elide", note))
            ctx.flow_fields.append(("%s.elide" % gw, note))
            ctx.prose_fields.append(("%s.elide" % gw, note))
            ctx.body_fields.append(("%s.elide" % gw, note))
        elif has_range:
            frm, to = seg.get("from"), seg.get("to")
            if not is_int(frm) or not is_int(to):
                err("%s: segment range needs integer 'from' and 'to'"
                    % gw)
                shape_ok = False
                continue
            if frm < 1 or to < frm:
                err("%s: invalid segment range %d-%d" % (gw, frm, to))
                shape_ok = False
                continue
            parsed.append(("range", frm, to))
        else:
            err("%s: segment must have either 'from'/'to' or 'elide'"
                % gw)
            shape_ok = False
    scene_ids = set()
    embedded_lines = []
    if shape_ok and parsed:
        # ascending / non-overlapping / gaps need elisions
        prev_to = None
        pending_elide = False
        order_ok = True
        for item in parsed:
            if item[0] == "elide":
                pending_elide = True
                continue
            _k, frm, to = item
            if prev_to is not None:
                if frm <= prev_to:
                    err("%s: segment ranges must be ascending and "
                        "non-overlapping (range starting at %d follows "
                        "a range ending at %d)" % (where, frm, prev_to))
                    order_ok = False
                elif frm > prev_to + 1 and not pending_elide:
                    err("%s: gap between line %d and line %d has no "
                        "elision segment between the ranges"
                        % (where, prev_to, frm))
                    order_ok = False
            prev_to = to
            pending_elide = False
        src_lines = None
        if order_ok:
            src_lines = read_source(ctx, sd, where)
        if src_lines is not None:
            total = len(src_lines)
            elide_no = 0
            for item in parsed:
                if item[0] == "elide":
                    elide_no += 1
                    eid = "E%d" % elide_no
                    scene_ids.add(eid)
                    ctx.register_id(eid, where)
                    embedded_lines.append({
                        "id": eid, "ln": "⋯", "elide": True,
                        "text": item[1]})
                    continue
                _k, frm, to = item
                if to > total:
                    err("%s: segment range %d-%d is outside the source "
                        "file (%d lines)" % (where, frm, to, total))
                    continue
                for num in range(frm, to + 1):
                    lid = "L%d" % num
                    scene_ids.add(lid)
                    ctx.register_id(lid, where)
                    line_html, _c = tokenize_line(
                        src_lines[num - 1], language or "")
                    embedded_lines.append(
                        {"id": lid, "ln": num, "html": line_html})
    ctx.expanded[slide_index] = embedded_lines
    beats = sd.get("beats")
    if beats is None:
        err("%s: missing required field 'beats'" % where)
        return
    if not isinstance(beats, list):
        err("%s: field 'beats' must be an array" % where)
        return
    if not beats:
        err("%s: field 'beats' must be non-empty" % where)
    for bi, b in enumerate(beats):
        check_beat(ctx, b, "%s.beats[%d]" % (where, bi),
                   scene_ids=scene_ids, ref_field="hl")
    single = sum(1 for b in beats
                 if isinstance(b, dict)
                 and isinstance(b.get("hl"), list) and len(b["hl"]) == 1)
    if len(beats) >= 3 and single > len(beats) / 2:
        warn("%s: %d of %d beats highlight a single line; annotations "
             "should group lines into business-logic units, not go "
             "line by line" % (where, single, len(beats)))


def check_trace(ctx, sd, where):
    req_str(sd, "heading", where)
    check_lead(ctx, sd, where)
    req_str(sd, "stateName", where)
    files = sd.get("files")
    if files is None:
        err("%s: missing required field 'files'" % where)
        files = []
    if not isinstance(files, list):
        err("%s: field 'files' must be an array" % where)
        files = []
    if isinstance(files, list) and not files:
        err("%s: field 'files' must be non-empty" % where)
    scene_ids = set()
    for fi, fobj in enumerate(files if isinstance(files, list) else []):
        fw = "%s.files[%d]" % (where, fi)
        if not isinstance(fobj, dict):
            err("%s: file must be an object" % fw)
            continue
        req_str(fobj, "name", fw)
        opt_str(fobj, "src", fw)
        records = fobj.get("records")
        if records is None:
            err("%s: missing required field 'records'" % fw)
            continue
        if not isinstance(records, list):
            err("%s: field 'records' must be an array" % fw)
            continue
        if not records:
            err("%s: field 'records' must be non-empty" % fw)
        for ri, rec in enumerate(records):
            rw = "%s.records[%d]" % (fw, ri)
            if not isinstance(rec, dict):
                err("%s: record must be an object" % rw)
                continue
            rid = req_str(rec, "id", rw)
            req_str(rec, "label", rw)
            req_str(rec, "text", rw)
            if "bad" in rec and rec["bad"] is not None and not is_bool(rec["bad"]):
                err("%s: field 'bad' must be a boolean" % rw)
            if is_str(rid):
                scene_ids.add(rid)
                ctx.register_id(rid, rw)
    beats = sd.get("beats")
    if beats is None:
        err("%s: missing required field 'beats'" % where)
        return
    if not isinstance(beats, list):
        err("%s: field 'beats' must be an array" % where)
        return
    if not beats:
        err("%s: field 'beats' must be non-empty" % where)
    for bi, b in enumerate(beats):
        bw = "%s.beats[%d]" % (where, bi)
        check_beat(ctx, b, bw, scene_ids=scene_ids, ref_field="on")
        if isinstance(b, dict):
            opt_str(b, "state", bw)
            opt_str(b, "ret", bw)


def check_wrap(ctx, sd, where):
    req_str(sd, "heading", where)
    essence = req_str(sd, "essence", where)
    if is_str(essence):
        ctx.flow_fields.append(("%s.essence" % where, essence))
        ctx.prose_fields.append(("%s.essence" % where, essence))
    heading = sd.get("heading")
    if is_str(heading):
        ctx.flow_fields.append(("%s.heading" % where, heading))
        ctx.prose_fields.append(("%s.heading" % where, heading))
    quiz = sd.get("quiz")
    if quiz is None:
        return
    if not isinstance(quiz, dict):
        err("%s: field 'quiz' must be an object" % where)
        return
    qw = "%s.quiz" % where
    q = req_str(quiz, "q", qw)
    why = req_str(quiz, "why", qw)
    if is_str(q):
        ctx.flow_fields.append(("%s.q" % qw, q))
        ctx.prose_fields.append(("%s.q" % qw, q))
    if is_str(why):
        ctx.flow_fields.append(("%s.why" % qw, why))
        ctx.prose_fields.append(("%s.why" % qw, why))
    choices = quiz.get("choices")
    if choices is None:
        err("%s: missing required field 'choices'" % qw)
        return
    if not isinstance(choices, list):
        err("%s: field 'choices' must be an array" % qw)
        return
    if len(choices) < 2:
        err("%s: quiz needs at least 2 choices, found %d"
            % (qw, len(choices)))
    ok_count = 0
    for ci, choice in enumerate(choices):
        cw = "%s.choices[%d]" % (qw, ci)
        if not isinstance(choice, dict):
            err("%s: choice must be an object" % cw)
            continue
        text = req_str(choice, "text", cw)
        if is_str(text):
            ctx.flow_fields.append(("%s.text" % cw, text))
            ctx.prose_fields.append(("%s.text" % cw, text))
        if "ok" not in choice or choice["ok"] is None:
            err("%s: missing required field 'ok'" % cw)
        elif not is_bool(choice["ok"]):
            err("%s: field 'ok' must be a boolean" % cw)
        elif choice["ok"] is True:
            ok_count += 1
    if choices and ok_count != 1:
        err("%s: quiz must have exactly one choice with ok:true, "
            "found %d" % (qw, ok_count))


def check_flow(ctx):
    lang = ctx.lang
    err_phrases = sorted(FLOW_ERROR.get(lang, []), key=len, reverse=True)
    warn_phrases = sorted(FLOW_WARN.get(lang, []), key=len, reverse=True)
    waiver_phrases = []
    for w in ctx.content.get("waivers") or []:
        if isinstance(w, dict) and is_str(w.get("phrase")):
            waiver_phrases.append(w["phrase"])

    def is_waived(phrase):
        for wp in waiver_phrases:
            if wp == phrase or (wp and phrase in wp):
                return True
        return False

    for label, text in ctx.flow_fields:
        plain = strip_tags(text)
        hay = plain.lower() if lang == "en" else plain
        err_spans = []
        for phrase in err_phrases:
            needle = phrase.lower() if lang == "en" else phrase
            start = 0
            while True:
                idx = hay.find(needle, start)
                if idx == -1:
                    break
                err_spans.append((idx, idx + len(needle)))
                if is_waived(phrase):
                    waived.append(
                        "%s: flow phrase %r waived" % (label, phrase))
                else:
                    err("%s: flow-narration phrase %r; copy must only "
                        "talk about the code itself, not the deck"
                        % (label, phrase))
                start = idx + len(needle)
        for phrase in warn_phrases:
            needle = phrase.lower() if lang == "en" else phrase
            start = 0
            while True:
                idx = hay.find(needle, start)
                if idx == -1:
                    break
                start = idx + len(needle)
                if any(idx >= s and idx < e for s, e in err_spans):
                    continue
                if is_waived(phrase):
                    waived.append(
                        "%s: flow phrase %r waived" % (label, phrase))
                else:
                    warn("%s: possible flow-narration phrase %r; "
                         "please confirm it describes the code, not "
                         "the deck" % (label, phrase))


def check_duplicates(ctx):
    if ctx.lang == "zh":
        def norm(s):
            return re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]+", "",
                          strip_tags(s))
        normed = [(label, norm(t)) for label, t in ctx.body_fields]
        normed = [(l, t) for l, t in normed if len(t) >= DUP_MIN_ZH]
        for i in range(len(normed)):
            for j in range(i + 1, len(normed)):
                (la, a), (lb, b) = normed[i], normed[j]
                m = difflib.SequenceMatcher(None, a, b).find_longest_match(
                    0, len(a), 0, len(b))
                shared = a[m.a:m.a + m.size]
                if m.size >= DUP_MIN_ZH and len(
                        re.findall(r"[\u4e00-\u9fff]", shared)) >= 4:
                    warn("possible duplicate statement: %s and %s share "
                         "%r; say each fact once in the body"
                         % (la, lb, shared))
    else:
        def words(s):
            return re.findall(r"[a-z0-9']+", strip_tags(s).lower())
        normed = [(label, words(t)) for label, t in ctx.body_fields]
        normed = [(l, t) for l, t in normed if len(t) >= DUP_MIN_EN]
        for i in range(len(normed)):
            for j in range(i + 1, len(normed)):
                (la, a), (lb, b) = normed[i], normed[j]
                m = difflib.SequenceMatcher(None, a, b).find_longest_match(
                    0, len(a), 0, len(b))
                if m.size >= DUP_MIN_EN:
                    shared = " ".join(a[m.a:m.a + m.size])
                    warn("possible duplicate statement: %s and %s share "
                         "the word run %r; say each fact once in the "
                         "body" % (la, lb, shared))


def validate(content, content_path, repo_arg):
    ctx = Ctx(content, "en", content_path, repo_arg)
    # --- top level ---
    if content.get("schemaVersion") is None:
        err("content: missing required field 'schemaVersion'")
    elif content.get("schemaVersion") != 1:
        err("content: schemaVersion must be 1, got %r"
            % (content.get("schemaVersion"),))
    lang = content.get("lang")
    if lang is None:
        err("content: missing required field 'lang'")
    elif lang not in ("en", "zh"):
        err("content: lang must be \"en\" or \"zh\", got %r" % (lang,))
    else:
        ctx.lang = lang
    # brand string anywhere in the content
    for path, text in walk_strings(content):
        if FORBIDDEN_BRAND in text:
            err("%s: the string %r is forbidden; the brand is %r"
                % (path, FORBIDDEN_BRAND, BRAND))
    # header
    header = content.get("header")
    if header is None:
        err("content: missing required field 'header'")
    elif not isinstance(header, dict):
        err("content: field 'header' must be an object")
    else:
        if "title" in header and header["title"] is not None:
            if header["title"] != BRAND:
                err("content.header: title must be %r when present "
                    "(the template hardcodes the brand); got %r"
                    % (BRAND, header["title"]))
        req_str(header, "sub", "content.header")
        opt_str(header, "tag", "content.header")
    opt_str(content, "drawerTitle", "content")
    # waivers
    waivers = content.get("waivers")
    if waivers is not None:
        if not isinstance(waivers, list):
            err("content: field 'waivers' must be an array")
        else:
            for wi, w in enumerate(waivers):
                ww = "content.waivers[%d]" % wi
                if not isinstance(w, dict):
                    err("%s: waiver must be an object" % ww)
                    continue
                phrase = req_str(w, "phrase", ww)
                reason = req_str(w, "reason", ww)
                if is_str(phrase) and not phrase:
                    err("%s: waiver 'phrase' must be non-empty" % ww)
                if is_str(reason) and not reason.strip():
                    err("%s: waiver must state a non-empty 'reason'" % ww)
    # slides
    slides = content.get("slides")
    if slides is None:
        err("content: missing required field 'slides'")
        return ctx
    if not isinstance(slides, list):
        err("content: field 'slides' must be an array")
        return ctx
    if not slides:
        err("content: field 'slides' must be non-empty")
        return ctx
    # scene order and counts (ranks non-decreasing)
    ranks = []
    counts = {"cover": 0, "tree": 0, "wrap": 0, "trace": 0}
    for si, sd in enumerate(slides):
        where = "slides[%d]" % si
        if not isinstance(sd, dict):
            err("%s: slide must be an object" % where)
            ranks.append(None)
            continue
        stype = sd.get("type")
        if stype is None:
            err("%s: missing required field 'type'" % where)
            ranks.append(None)
            continue
        if stype not in ("cover", "tree", "code", "trace", "wrap"):
            err("%s: unknown scene type %r" % (where, stype))
            ranks.append(None)
            continue
        opt_str(sd, "title", where)
        if stype in counts:
            counts[stype] += 1
        if stype == "cover":
            ranks.append(0)
        elif stype == "tree":
            ranks.append(1)
        elif stype == "trace":
            ranks.append(3)
        elif stype == "wrap":
            ranks.append(5)
        elif stype == "code":
            kind = sd.get("kind")
            if kind is None:
                err("%s: code scene is missing required field 'kind' "
                    "(skeleton or real)" % where)
                ranks.append(None)
            elif kind not in ("skeleton", "real"):
                err("%s: kind must be \"skeleton\" or \"real\", got %r"
                    % (where, kind))
                ranks.append(None)
            elif kind == "skeleton":
                ranks.append(2)
            else:
                ranks.append(4)
    if counts["cover"] != 1:
        err("content: exactly one cover scene is required, found %d"
            % counts["cover"])
    if counts["tree"] != 1:
        err("content: exactly one tree scene is required, found %d"
            % counts["tree"])
    if counts["wrap"] != 1:
        err("content: exactly one wrap scene is required, found %d"
            % counts["wrap"])
    if counts["trace"] > 1:
        err("content: at most one trace scene is allowed, found %d"
            % counts["trace"])
    if isinstance(slides[0], dict) and slides[0].get("type") != "cover":
        err("content: slides[0] must be the cover scene")
    if len(slides) >= 2 and isinstance(slides[1], dict) \
            and slides[1].get("type") != "tree":
        err("content: slides[1] must be the tree scene")
    if isinstance(slides[-1], dict) and slides[-1].get("type") != "wrap":
        err("content: the last slide must be the wrap scene")
    known = [r for r in ranks]
    if all(r is not None for r in known):
        for i in range(1, len(known)):
            if known[i] < known[i - 1]:
                err("content: scenes are out of order at slides[%d]; "
                    "required order is cover, tree, code skeleton, "
                    "trace, code real, wrap" % i)
                break
    # per-scene checks
    for si, sd in enumerate(slides):
        if not isinstance(sd, dict):
            continue
        stype = sd.get("type")
        where = "slides[%d](%s)" % (si, stype)
        if stype == "cover":
            check_cover(ctx, sd, where)
        elif stype == "tree":
            check_tree(ctx, sd, where)
        elif stype == "code":
            if sd.get("kind") == "skeleton":
                check_skeleton(ctx, sd, where)
            elif sd.get("kind") == "real":
                check_real(ctx, sd, where, si)
            else:
                # kind missing/invalid already reported; still check the
                # fields shared by code scenes.
                req_str(sd, "heading", where)
                req_str(sd, "lead", where)
                req_str(sd, "fileLabel", where)
                req_str(sd, "language", where)
                if sd.get("beats") is None:
                    err("%s: missing required field 'beats'" % where)
        elif stype == "trace":
            check_trace(ctx, sd, where)
        elif stype == "wrap":
            check_wrap(ctx, sd, where)
    # prose allowlist
    for label, text in ctx.prose_fields:
        check_prose(text, label)
    # flow narration (scoped fields only)
    check_flow(ctx)
    # duplicates (body fields only)
    check_duplicates(ctx)
    if ctx.ex_count > EX_WARN:
        warn("the deck has %d examples; only give examples to genuinely "
             "counterintuitive concepts" % ctx.ex_count)
    return ctx


# ---------------------------------------------------------------- embedding

def embed_content(ctx):
    content = ctx.content
    embedded = {"lang": content.get("lang")}
    header = content.get("header") or {}
    new_header = {}
    if is_str(header.get("sub")):
        new_header["sub"] = header["sub"]
    if is_str(header.get("tag")):
        new_header["tag"] = header["tag"]
    embedded["header"] = new_header
    if is_str(content.get("drawerTitle")):
        embedded["drawerTitle"] = content["drawerTitle"]
    slides_out = []
    for si, sd in enumerate(content.get("slides") or []):
        if not isinstance(sd, dict):
            continue
        slide = copy.deepcopy(sd)
        if sd.get("type") == "code" and sd.get("kind") == "skeleton":
            language = sd.get("language") or ""
            lines_out = []
            seq = 0
            for ln in sd.get("lines") or []:
                if not isinstance(ln, dict):
                    continue
                if ln.get("elide") is True:
                    lines_out.append({
                        "id": ln.get("id"), "ln": "⋯", "elide": True,
                        "text": ln.get("text")})
                else:
                    seq += 1
                    line_html, _c = tokenize_line(
                        ln.get("text") or "", language)
                    lines_out.append({
                        "id": ln.get("id"), "ln": str(seq),
                        "html": line_html})
            slide["lines"] = lines_out
        elif sd.get("type") == "code" and sd.get("kind") == "real":
            for f in ("sourceFile", "sourceRev", "segments"):
                slide.pop(f, None)
            slide["lines"] = ctx.expanded.get(si, [])
        slides_out.append(slide)
    embedded["slides"] = slides_out
    return embedded


def assemble(embedded):
    if not TEMPLATE.is_file():
        err("template not found: %s" % TEMPLATE)
        return None
    tpl = TEMPLATE.read_text(encoding="utf-8")
    try:
        begin = tpl.index("/*__CONTENT_BEGIN__*/")
        end = tpl.index("/*__CONTENT_END__*/")
    except ValueError:
        err("template is missing the __CONTENT_BEGIN__ / "
            "__CONTENT_END__ markers")
        return None
    if end < begin:
        err("template content markers are out of order")
        return None
    payload = json.dumps(embedded, ensure_ascii=False, indent=2)
    payload = payload.replace("<", "\\u003c")
    injected = "/*__CONTENT_BEGIN__*/\nconst CONTENT = " + payload + ";\n"
    result = tpl[:begin] + injected + tpl[end:]
    # CSP (T09): hash every inline script block of the assembled output.
    if "<!--__CSP_META__-->" in result:
        blocks = re.findall(r"<script[^>]*>(.*?)</script>", result,
                            re.S)
        hashes = []
        for block in blocks:
            digest = hashlib.sha256(block.encode("utf-8")).digest()
            hashes.append("'sha256-%s'"
                          % base64.b64encode(digest).decode("ascii"))
        script_src = " ".join(hashes) if hashes else "'none'"
        meta = ('<meta http-equiv="Content-Security-Policy" '
                'content="default-src \'none\'; script-src %s; '
                'style-src \'unsafe-inline\'; img-src data:; '
                'media-src data:">' % script_src)
        result = result.replace("<!--__CSP_META__-->", meta, 1)
    return result


def js_check(assembled):
    node = shutil.which("node")
    if not node:
        warn("node not found; skipping the JavaScript syntax check")
        return
    blocks = re.findall(r"<script[^>]*>(.*?)</script>", assembled, re.S)
    if not blocks:
        warn("no inline script blocks found; skipping the JavaScript "
             "syntax check")
        return
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(
                "w", suffix=".js", delete=False,
                encoding="utf-8") as f:
            f.write("\n".join(blocks))
            tmp = f.name
        r = subprocess.run([node, "--check", tmp],
                           capture_output=True, text=True)
        if r.returncode != 0:
            err("JavaScript syntax check failed for the assembled "
                "deck:\n" + r.stderr.strip())
    finally:
        if tmp:
            try:
                os.unlink(tmp)
            except OSError:
                pass


def write_atomic(out_path, text):
    out_path = Path(out_path)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(
                "w", dir=str(out_path.parent), suffix=".tmp",
                delete=False, encoding="utf-8") as f:
            f.write(text)
            tmp = f.name
        os.replace(tmp, str(out_path))
        tmp = None
    finally:
        if tmp:
            try:
                os.unlink(tmp)
            except OSError:
                pass


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(
        description="teach-me-the-code: check + build a deck from a "
                    "schema v1 content JSON")
    ap.add_argument("content", help="content JSON file")
    ap.add_argument("-o", "--out", help="output HTML path")
    ap.add_argument("--repo", help="repository directory that "
                                   "sourceFile paths are relative to "
                                   "(default: the git root of the "
                                   "content file's directory)")
    ap.add_argument("--check-only", action="store_true",
                    help="check only, do not write output")
    args = ap.parse_args()

    if not args.check_only and not args.out:
        print("ERROR: build mode requires -o <output path>",
              file=sys.stderr)
        return 2

    content_path = Path(args.content)
    try:
        raw = content_path.read_text(encoding="utf-8")
    except OSError as exc:
        print("ERROR: cannot read content file %s: %s"
              % (args.content, exc))
        return 1
    try:
        content = json.loads(raw)
    except json.JSONDecodeError as exc:
        print("ERROR: invalid JSON in %s: line %d column %d: %s"
              % (args.content, exc.lineno, exc.colno, exc.msg))
        return 1
    if not isinstance(content, dict):
        print("ERROR: invalid content in %s: the top level must be a "
              "JSON object" % args.content)
        return 1

    ctx = validate(content, content_path, args.repo)

    assembled = None
    if not errors:
        embedded = embed_content(ctx)
        assembled = assemble(embedded)
    if assembled is not None and not errors:
        js_check(assembled)
    if not args.check_only and assembled is not None and not errors:
        try:
            write_atomic(Path(args.out), assembled)
        except OSError as exc:
            err("could not write output %s: %s" % (args.out, exc))

    for m in errors:
        print("ERROR:", m)
    for m in warnings:
        print("WARN: ", m)
    for m in waived:
        print("WAIVED:", m)
    if errors:
        print("\nCheck failed: %d error(s), %d warning(s). Fix them "
              "and run again." % (len(errors), len(warnings)))
        return 1
    print("\nCheck passed (%d warning(s) for human review)."
          % len(warnings)
          + ("" if args.check_only else " Wrote %s." % args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
