"""Regression tests for scripts/build_deck.py (schema v1).

Stdlib unittest only; the builder is invoked via subprocess with
sys.executable. Run from the repo root:

    python3 -m unittest discover -s tests -v

Covers TODOS items T04, T05, T06, T08, T09, T10, T11, T13/T35
(example decks), T16, T32, T33, plus static template regressions.
"""
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BUILDER = REPO / "scripts" / "build_deck.py"
TEMPLATE = REPO / "assets" / "deck-template.html"
FMS_REPO = Path.home() / "workspace" / "projects" / "find-my-session"


def run_builder(content_path, out=None, repo=None, cwd=None,
                check_only=False):
    cmd = [sys.executable, str(BUILDER), str(content_path)]
    if check_only:
        cmd.append("--check-only")
    else:
        cmd += ["-o", str(out)]
    if repo is not None:
        cmd += ["--repo", str(repo)]
    return subprocess.run(cmd, check=False, capture_output=True,
                          text=True, cwd=str(cwd) if cwd else None)


def write_content(tmpdir, content, name="content.json"):
    p = Path(tmpdir) / name
    if isinstance(content, str):
        p.write_text(content, encoding="utf-8")
    else:
        p.write_text(json.dumps(content, ensure_ascii=False),
                     encoding="utf-8")
    return p


def base_en():
    """A minimal valid English deck: cover, tree, skeleton, wrap."""
    return {
        "schemaVersion": 1,
        "lang": "en",
        "header": {"sub": "widget · Add a gadget", "tag": "test"},
        "drawerTitle": "Files",
        "slides": [
            {"type": "cover", "title": "Cover",
             "heading": "How <code>gadget()</code> counts things",
             "intro": "A short introduction to the gadget change.",
             "points": [{"t": "One idea",
                         "d": "A single point describing the change."}]},
            {"type": "tree", "title": "Locate",
             "heading": "Where the gadget lives",
             "lead": "The change adds one module under the source tree.",
             "rows": [{"text": "proj/"},
                      {"text": "├─ gadget.py",
                       "role": "home of the gadget function",
                       "target": True}],
             "beats": [
                 {"t": "Few files move",
                  "b": "Only the new module carries fresh logic here."},
                 {"t": "The function to follow",
                  "b": "gadget takes a list and returns its length."}]},
            {"type": "code", "kind": "skeleton", "title": "Skeleton",
             "heading": "The skeleton flow",
             "lead": "Three lines carry the whole counting job.",
             "fileLabel": "gadget · skeleton", "language": "python",
             "lines": [
                 {"id": "sk1",
                  "text": "def gadget(items):  # items: values handed "
                          "in by the caller"},
                 {"id": "sk2",
                  "text": "    count = 0  # running tally, starts at "
                          "zero"},
                 {"id": "sk3", "text": "    return count"}],
             "beats": [
                 {"t": "Purpose",
                  "b": "Callers pass raw values and need a plain "
                       "number back.", "hl": []},
                 {"t": "Tally in, number out",
                  "b": "The tally begins at zero and the same variable "
                       "leaves at the end.", "hl": ["sk2", "sk3"]}]},
            {"type": "wrap", "title": "Wrap", "heading": "Wrap-up",
             "essence": "gadget counts its input and hands the tally "
                        "back.",
             "quiz": {"q": "What does gadget return?",
                      "choices": [{"text": "A number", "ok": True},
                                  {"text": "A string", "ok": False}],
                      "why": "The final line returns the tally "
                             "variable."}},
        ],
    }


def trace_scene():
    return {"type": "trace", "title": "Trace", "heading": "One run",
            "lead": "Feeding two values shows the tally moving.",
            "stateName": "count",
            "files": [{"name": "input list",
                       "records": [{"id": "rec1", "label": "Item 1",
                                    "text": "first value"}]}],
            "beats": [
                {"t": "Start", "b": "Nothing counted yet.",
                 "on": [], "state": "0"},
                {"t": "One in", "b": "The tally climbs to one.",
                 "on": ["rec1"], "state": "1"}]}


def real_scene(source_file="src.py", rev=None):
    sd = {"type": "code", "kind": "real", "title": "Real",
          "heading": "The real code",
          "lead": "Three lines hold the whole implementation.",
          "fileLabel": "src.py", "language": "python",
          "sourceFile": source_file,
          "segments": [{"from": 1, "to": 3}],
          "beats": [{"t": "The constant",
                     "b": "VALUE names the starting text.",
                     "hl": ["L1"]}]}
    if rev is not None:
        sd["sourceRev"] = rev
    return sd


SRC_V1 = 'VALUE = "alpha-one"\n\ndef gadget(items):\n    return len(items)\n'


def with_real(content, repo_dir, rev=None):
    """Insert a real scene (backed by src.py in repo_dir) before wrap."""
    (Path(repo_dir) / "src.py").write_text(SRC_V1, encoding="utf-8")
    c = copy.deepcopy(content)
    c["slides"].insert(len(c["slides"]) - 1, real_scene(rev=rev))
    return c


class BuilderCase(unittest.TestCase):
    def build(self, content, repo=None):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        cpath = write_content(tmp.name, content)
        out = Path(tmp.name) / "out.html"
        r = run_builder(cpath, out=out, repo=repo)
        return r, out

    def assert_build_error(self, content, repo=None):
        r, _out = self.build(content, repo=repo)
        self.assertNotEqual(r.returncode, 0,
                            "expected failure, got success:\n" + r.stdout)
        self.assertIn("ERROR", r.stdout + r.stderr)
        return r


class TestValid(BuilderCase):
    def test_valid_content_builds_clean(self):
        r, out = self.build(base_en())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("0 warning", r.stdout)
        self.assertTrue(out.is_file())


class TestT04MissingFields(BuilderCase):
    def test_missing_header(self):
        c = base_en()
        del c["header"]
        self.assert_build_error(c)

    def test_cover_missing_points(self):
        c = base_en()
        del c["slides"][0]["points"]
        self.assert_build_error(c)

    def test_code_scene_missing_filelabel_and_lead(self):
        c = base_en()
        del c["slides"][2]["fileLabel"]
        del c["slides"][2]["lead"]
        self.assert_build_error(c)

    def test_beat_missing_t(self):
        c = base_en()
        del c["slides"][2]["beats"][0]["t"]
        self.assert_build_error(c)

    def test_code_scene_missing_beats(self):
        c = base_en()
        del c["slides"][2]["beats"]
        self.assert_build_error(c)


class TestT05KindAndRealRequirements(BuilderCase):
    def test_missing_kind(self):
        c = base_en()
        del c["slides"][2]["kind"]
        self.assert_build_error(c)

    def test_real_without_sourcefile(self):
        with tempfile.TemporaryDirectory() as td:
            c = with_real(base_en(), td)
            real = c["slides"][3]
            del real["sourceFile"]
            self.assert_build_error(c, repo=td)

    def test_real_without_segments(self):
        with tempfile.TemporaryDirectory() as td:
            c = with_real(base_en(), td)
            real = c["slides"][3]
            del real["segments"]
            self.assert_build_error(c, repo=td)


class TestT06RepoResolution(BuilderCase):
    def test_same_result_from_different_cwd_and_no_path_leak(self):
        with tempfile.TemporaryDirectory() as td:
            repo_dir = Path(td) / "repo"
            repo_dir.mkdir()
            c = with_real(base_en(), repo_dir)
            cpath = write_content(repo_dir, c)
            out1 = Path(td) / "one.html"
            out2 = Path(td) / "two.html"
            r1 = run_builder(cpath, out=out1, repo=repo_dir, cwd="/")
            r2 = run_builder(cpath, out=out2, repo=repo_dir, cwd=td)
            self.assertEqual(r1.returncode, 0, r1.stdout)
            self.assertEqual(r2.returncode, 0, r2.stdout)
            b1 = out1.read_bytes()
            self.assertEqual(b1, out2.read_bytes())
            text = b1.decode("utf-8")
            self.assertNotIn("sourceFile", text)
            self.assertNotIn(str(repo_dir), text)
            self.assertNotIn(td, text)


class TestT08FlowCheckScope(BuilderCase):
    def test_hover_tooltip_annotation_builds(self):
        c = base_en()
        c["slides"][2]["beats"][0]["b"] = (
            "This commit adds a hover tooltip to the button.")
        r, _out = self.build(c)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_skeleton_comment_mentioning_drawer_builds(self):
        c = base_en()
        c["slides"][2]["lines"][0]["text"] = (
            "def gadget(items):  # opens the drawer panel")
        r, _out = self.build(c)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_flow_narration_in_zh_lead_fails(self):
        c = base_en()
        c["lang"] = "zh"
        c["slides"][2]["lead"] = "这一页看完，目录会收成抽屉"
        self.assert_build_error(c)


class TestT09ProseSafety(BuilderCase):
    def test_img_onerror_in_intro_errors(self):
        c = base_en()
        c["slides"][0]["intro"] = '<img src=x onerror="alert(1)">hi'
        self.assert_build_error(c)

    def test_unescaped_generics_in_lead_errors_with_escape_hint(self):
        c = base_en()
        c["slides"][2]["lead"] = "It returns List<String> values."
        r = self.assert_build_error(c)
        self.assertIn("escape", (r.stdout + r.stderr).lower())


class TestT10OutputSafety(BuilderCase):
    def test_script_close_tag_in_plain_field_builds_escaped(self):
        c = base_en()
        c["header"]["sub"] = "demo </script> tail"
        r, out = self.build(c)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        raw = out.read_text(encoding="utf-8")
        self.assertIn("\\u003c", raw)

    def test_failing_build_leaves_no_output_file(self):
        c = base_en()
        del c["header"]
        r, out = self.build(c)
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(out.exists())


class TestT11IdsAndReferences(BuilderCase):
    def with_trace(self, content):
        c = copy.deepcopy(content)
        c["slides"].insert(3, trace_scene())
        return c

    def test_hl_referencing_another_scene_errors(self):
        c = self.with_trace(base_en())
        c["slides"][2]["beats"][0]["hl"] = ["rec1"]
        self.assert_build_error(c)

    def test_record_id_colliding_with_line_id_errors(self):
        c = self.with_trace(base_en())
        c["slides"][3]["files"][0]["records"][0]["id"] = "sk1"
        c["slides"][3]["beats"][1]["on"] = ["sk1"]
        self.assert_build_error(c)

    def test_reserved_line_id_errors(self):
        c = base_en()
        c["slides"][2]["lines"][0]["id"] = "stage"
        self.assert_build_error(c)


class TestT16Rules(BuilderCase):
    def test_quiz_with_zero_ok_errors(self):
        c = base_en()
        c["slides"][3]["quiz"]["choices"][0]["ok"] = False
        self.assert_build_error(c)

    def test_quiz_with_two_ok_errors(self):
        c = base_en()
        c["slides"][3]["quiz"]["choices"][1]["ok"] = True
        self.assert_build_error(c)

    def test_two_tree_scenes_error(self):
        c = base_en()
        c["slides"].insert(2, copy.deepcopy(c["slides"][1]))
        self.assert_build_error(c)

    def test_scenes_out_of_order_error(self):
        c = base_en()
        c["slides"][1], c["slides"][2] = c["slides"][2], c["slides"][1]
        self.assert_build_error(c)

    def test_forbidden_brand_in_header_sub_errors(self):
        c = base_en()
        c["header"]["sub"] = "widget · 代码精讲"
        self.assert_build_error(c)

    def test_invalid_json_exits_1_without_traceback(self):
        with tempfile.TemporaryDirectory() as td:
            cpath = write_content(td, "{ this is not json")
            out = Path(td) / "out.html"
            r = run_builder(cpath, out=out)
            self.assertEqual(r.returncode, 1)
            self.assertNotIn("Traceback", r.stderr)
            self.assertNotIn("Traceback", r.stdout)
            self.assertIn("line", (r.stdout + r.stderr).lower())


class TestT32SourceRev(BuilderCase):
    def git(self, repo, *args):
        env = dict(os.environ, GIT_AUTHOR_NAME="Test",
                   GIT_AUTHOR_EMAIL="test@example.com",
                   GIT_COMMITTER_NAME="Test",
                   GIT_COMMITTER_EMAIL="test@example.com")
        return subprocess.run(["git", "-C", str(repo)] + list(args),
                              capture_output=True, text=True,
                              env=env, check=True)

    def test_deck_shows_pinned_revision_after_head_moves(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "proj"
            repo.mkdir()
            self.git(repo, "init", "-q")
            (repo / "src.py").write_text(SRC_V1, encoding="utf-8")
            self.git(repo, "add", "src.py")
            self.git(repo, "commit", "-q", "-m", "first")
            rev1 = self.git(repo, "rev-parse", "HEAD").stdout.strip()
            (repo / "src.py").write_text(
                SRC_V1.replace("alpha-one", "beta-two"),
                encoding="utf-8")
            self.git(repo, "add", "src.py")
            self.git(repo, "commit", "-q", "-m", "second")

            c = base_en()
            c["slides"].insert(3, real_scene(rev=rev1))
            cpath = write_content(td, c)
            content_text = cpath.read_text(encoding="utf-8")
            self.assertNotIn("alpha-one", content_text)
            self.assertNotIn('VALUE = ', content_text)
            out = Path(td) / "deck.html"
            r = run_builder(cpath, out=out, repo=repo)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            text = out.read_text(encoding="utf-8")
            begin = text.index("/*__CONTENT_BEGIN__*/")
            end = text.index("/*__CONTENT_END__*/")
            payload = text[begin:end]
            self.assertIn("alpha-one", payload)
            self.assertNotIn("beta-two", payload)


class TestT33Tokenizer(BuilderCase):
    def test_built_output_contains_highlight_spans(self):
        r, out = self.build(base_en())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        raw = out.read_text(encoding="utf-8")
        plain = raw.replace("\\u003c", "<").replace('\\"', '"')
        self.assertIn('<span class="k">', plain)
        self.assertIn('<span class="c">', plain)


class TestExamples(BuilderCase):
    def check_example(self, content_rel, repo_arg):
        content = REPO / content_rel
        self.assertTrue(content.is_file(), "missing " + content_rel)
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "deck.html"
            r = run_builder(content, out=out, repo=repo_arg)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertNotIn("WARN", r.stdout)
            self.assertIn("0 warning", r.stdout)

    def test_parse_duration_en(self):
        self.check_example("examples/parse-duration/content.json", REPO)

    def test_parse_duration_zh(self):
        self.check_example("examples/parse-duration-zh/content.json",
                           REPO)

    @unittest.skipUnless((FMS_REPO / ".git").exists(),
                         "find-my-session clone not present")
    def test_find_my_session_codebuddy_cn(self):
        self.check_example(
            "examples/find-my-session-codebuddy-cn/content.json",
            FMS_REPO)


class TestTemplateStatics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tpl = TEMPLATE.read_text(encoding="utf-8")

    def test_drawer_collapse_offset(self):
        self.assertIn("translateX(-278px)", self.tpl)

    def test_drawer_handle_aria_expanded(self):
        self.assertIn("aria-expanded", self.tpl)

    def test_no_set_interval(self):
        self.assertNotIn("setInterval", self.tpl)

    def test_inert_used(self):
        self.assertIn("inert", self.tpl)

    def test_data_id_lookups(self):
        self.assertIn("data-id", self.tpl)

    def test_tab_size_4(self):
        self.assertRegex(self.tpl, r"tab-size:\s*4")

    def test_local_storage_theme(self):
        self.assertIn("localStorage", self.tpl)

    def test_statebox_label_font_size(self):
        line = next(ln for ln in self.tpl.splitlines()
                    if ".statebox .lbl" in ln)
        self.assertIn("font-size:12px", line)

    def test_no_forbidden_brand_in_skill_template_builder(self):
        brand = "代码精讲"
        skill = (REPO / "SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn(brand, skill)
        self.assertNotIn(brand, self.tpl)
        builder = BUILDER.read_text(encoding="utf-8")
        # The builder must name the string once, as the forbidden-brand
        # constant it checks for; it must not appear anywhere else.
        hits = [ln for ln in builder.splitlines() if brand in ln]
        self.assertEqual(len(hits), 1, hits)
        self.assertIn("FORBIDDEN_BRAND", hits[0])


if __name__ == "__main__":
    unittest.main()
