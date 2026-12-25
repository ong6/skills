import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest


ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


lint = load("lint_skill")
inventory = load("inventory")


def write_skill(root: Path, name: str, frontmatter: str, body: str = "# Skill\n") -> Path:
    folder = root / name
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_text(f"---\n{frontmatter}\n---\n\n{body}", encoding="utf-8")
    return folder


class FrontmatterTests(unittest.TestCase):
    def test_folded_block_scalar_joins_lines(self):
        fields, body = lint.parse_frontmatter("---\nname: demo\ndescription: >-\n  one\n  two\n---\nbody\n")
        self.assertEqual({"name": "demo", "description": "one two"}, fields)
        self.assertEqual("body", body)

    def test_plain_value_with_colon_space_is_rejected(self):
        with self.assertRaises(ValueError):
            lint.parse_frontmatter("---\nname: demo\ndescription: Use for x. Not for: y.\n---\n")

    def test_unclosed_frontmatter_is_rejected(self):
        with self.assertRaises(ValueError):
            lint.parse_frontmatter("---\nname: demo\n")

    def test_metadata_mapping_is_parsed(self):
        fields, body = lint.parse_frontmatter(
            "---\nname: demo\ndescription: Use for x; not y.\nmetadata:\n  author: team\n  version: \"1.0\"\n---\nbody\n"
        )
        self.assertEqual("demo", fields["name"])
        self.assertIn("author: team", fields["metadata"])
        self.assertEqual("body", body)


class LintTests(unittest.TestCase):
    def test_this_skill_passes_its_own_lint(self):
        with tempfile.TemporaryDirectory() as directory:
            installed = Path(directory) / "skillsmith"
            installed.symlink_to(ROOT)
            errors, warnings = lint.lint(installed)
        self.assertEqual([], errors)
        self.assertEqual([], warnings)

    def test_good_skill_passes(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = write_skill(
                Path(directory),
                "fix-flaky-tests",
                "name: fix-flaky-tests\ndescription: Use when a test fails intermittently; not for deterministic failures.",
            )
            self.assertEqual(([], []), lint.lint(folder))

    def test_hard_rules_are_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = write_skill(
                Path(directory),
                "demo",
                "name: Demo_Skill\ndescription: Use for <thing>.",
                "See [missing](references/missing.md).\n" + "line\n" * 501,
            )
            errors, _ = lint.lint(folder)
        joined = "\n".join(errors)
        self.assertIn("lowercase letters", joined)
        self.assertIn("angle brackets", joined)
        self.assertIn("broken link", joined)
        self.assertIn("body is", joined)

    def test_name_must_match_folder(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = write_skill(Path(directory), "folder", "name: other\ndescription: Use for x; not y.")
            errors, _ = lint.lint(folder)
        self.assertIn("does not match folder", errors[0])

    def test_weak_trigger_and_policy_mismatch_warn(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = write_skill(Path(directory), "demo", "name: demo\ndescription: A helpful helper.")
            (folder / "agents").mkdir()
            (folder / "agents" / "openai.yaml").write_text(
                "policy:\n  allow_implicit_invocation: false\n", encoding="utf-8"
            )
            errors, warnings = lint.lint(folder)
        self.assertEqual([], errors)
        joined = "\n".join(warnings)
        self.assertIn("reads as a summary", joined)
        self.assertIn("near-miss", joined)
        self.assertIn("explicit-only", joined)

    def test_spec_rules_from_the_agent_skills_standard(self):
        with tempfile.TemporaryDirectory() as directory:
            reserved = write_skill(Path(directory), "claude-helper",
                                   "name: claude-helper\ndescription: Use for x; not y.")
            double = write_skill(Path(directory), "pdf--tools",
                                 "name: pdf--tools\ndescription: Use for x; not y.")
            self.assertIn("reserved words", "\n".join(lint.lint(reserved)[0]))
            self.assertIn("single hyphens", "\n".join(lint.lint(double)[0]))

    def test_spec_fields_pass_and_client_only_fields_warn(self):
        with tempfile.TemporaryDirectory() as directory:
            spec = write_skill(Path(directory), "spec",
                               "name: spec\ndescription: Use for x; not y.\nlicense: MIT\n"
                               "compatibility: Requires git\nmetadata:\n  author: team",
                               "```markdown\n[example](references/does-not-exist.md)\n```\n")
            client = write_skill(Path(directory), "client",
                                 "name: client\ndescription: Use for x; not y.\n"
                                 "disable-model-invocation: true")
            self.assertEqual(([], []), lint.lint(spec))
            errors, warnings = lint.lint(client)
        self.assertEqual([], errors)
        self.assertIn("outside the Agent Skills spec", "\n".join(warnings))

    def test_voice_size_paths_and_readme_warn(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = write_skill(Path(directory), "demo",
                                 "name: demo\ndescription: I can help when you need x; not y.",
                                 "Run scripts\\run.py first.\n" + "word " * 4000)
            (folder / "README.md").write_text("# Demo\n", encoding="utf-8")
            errors, warnings = lint.lint(folder)
        self.assertEqual([], errors)
        joined = "\n".join(warnings)
        for expected in ("third person", "about", "backslash", "README.md inside"):
            self.assertIn(expected, joined)


class ReferenceLayoutTests(unittest.TestCase):
    DESCRIPTION = "name: demo\ndescription: Use for x; not y."

    def lint_with(self, body, files):
        with tempfile.TemporaryDirectory() as directory:
            folder = write_skill(Path(directory), "demo", self.DESCRIPTION, body)
            for relative, text in files.items():
                path = folder / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")
            return lint.lint(folder)

    def test_shouted_directives_and_overtrigger_wording_warn(self):
        with tempfile.TemporaryDirectory() as tmp:
            body = ("# Skill\n\nCRITICAL: You MUST run the check. NEVER skip it.\n"
                    "If in doubt, use this skill.\n")
            folder = write_skill(Path(tmp), "loud", "name: loud\ndescription: Use for x; not y.", body)
            errors, warnings = lint.lint(folder)
            self.assertEqual([], errors)
            self.assertTrue(any("shouted directives" in w for w in warnings))
            self.assertTrue(any("over-trigger" in w for w in warnings))

    def test_plain_rules_and_fenced_output_do_not_warn(self):
        with tempfile.TemporaryDirectory() as tmp:
            body = ("# Skill\n\nRun the check before saving, because a bad save is not undoable. "
                    "One MUST is fine.\n\n```text\nCRITICAL MUST NEVER ALWAYS\n```\n")
            folder = write_skill(Path(tmp), "calm", "name: calm\ndescription: Use for x; not y.", body)
            _, warnings = lint.lint(folder)
            self.assertFalse(any("shouted" in w or "over-trigger" in w for w in warnings))

    def test_listing_cap_counts_when_to_use(self):
        with tempfile.TemporaryDirectory() as tmp:
            front = "name: wide\ndescription: Use for x; not y.\nwhen_to_use: " + "trigger phrase " * 120
            folder = write_skill(Path(tmp), "wide", front)
            _, warnings = lint.lint(folder)
            self.assertTrue(any("cuts the listing" in w for w in warnings))

    def test_long_reference_needs_a_contents_list(self):
        long_text = "# Guide\n" + "line\n" * 120
        _, warnings = self.lint_with("See [guide](references/guide.md).\n",
                                     {"references/guide.md": long_text})
        self.assertIn("no contents list", "\n".join(warnings))

        contents = "# Guide\n\n## Contents\n- Setup\n- Usage\n\n" + "line\n" * 120
        self.assertEqual(([], []), self.lint_with("See [guide](references/guide.md).\n",
                                                  {"references/guide.md": contents}))
        anchors = "# Guide\n\n- [Setup](#setup)\n- [Usage](#usage)\n- [Errors](#errors)\n" + "line\n" * 120
        self.assertEqual(([], []), self.lint_with("See [guide](references/guide.md).\n",
                                                  {"references/guide.md": anchors}))

    def test_short_reference_needs_no_contents_list(self):
        self.assertEqual(([], []), self.lint_with("See [guide](references/guide.md).\n",
                                                  {"references/guide.md": "# Guide\n" + "line\n" * 90}))

    def test_reference_reached_only_through_another_reference_warns(self):
        _, warnings = self.lint_with(
            "See [advanced](references/advanced.md).\n",
            {"references/advanced.md": "Details in [details](details.md).\n",
             "references/details.md": "# Details\n"},
        )
        self.assertIn("references/details.md is reachable only through references/advanced.md",
                      "\n".join(warnings))

    def test_prose_path_counts_as_a_reference(self):
        self.assertEqual(([], []), self.lint_with(
            "Schemas are documented in references/contract.md.\n",
            {"references/contract.md": "# Contract\n"},
        ))

    def test_orphan_reference_warns_but_folder_docs_do_not(self):
        _, warnings = self.lint_with("# Skill\n", {"references/orphan.md": "# Orphan\n",
                                                   "CHANGELOG.md": "# About\n", "tests/fixture.md": "x\n"})
        self.assertEqual(["references/orphan.md is never referenced from SKILL.md"], warnings)


class DependencyTests(unittest.TestCase):
    DESCRIPTION = "name: demo\ndescription: Use for x; not y."

    def lint_with(self, body, script):
        with tempfile.TemporaryDirectory() as directory:
            folder = write_skill(Path(directory), "demo", self.DESCRIPTION, body)
            (folder / "scripts").mkdir()
            (folder / "scripts" / "run.py").write_text(script, encoding="utf-8")
            (folder / "scripts" / "helper.py").write_text("VALUE = 1\n", encoding="utf-8")
            return lint.lint(folder)

    def test_import_named_as_a_skill_is_composed(self):
        self.assertEqual(([], []), self.lint_with(
            "Run scripts/tool.py; it loads the `othertool` skill's scripts.\n", "import othertool\n"))

    def test_type_checking_imports_are_not_dependencies(self):
        script = "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    from othertool import Thing\n"
        self.assertEqual(([], []), self.lint_with("Run scripts/tool.py.\n", script))

    def test_third_party_import_needs_an_install_line(self):
        script = "import json\nimport httpx\nfrom helper import VALUE\nimport bpy\n"
        _, warnings = self.lint_with("Run `python3 scripts/run.py`.\n", script)
        self.assertEqual(["scripts/run.py imports httpx; give the install line next to the script"],
                         warnings)
        self.assertEqual(([], []), self.lint_with(
            "Run `pip install httpx`, then `python3 scripts/run.py`.\n", script))

    def test_stdlib_only_script_needs_nothing(self):
        self.assertEqual(([], []), self.lint_with("Run `python3 scripts/run.py`.\n",
                                                  "import json\nfrom helper import VALUE\n"))

    def test_inline_dependency_script_must_run_through_uv(self):
        script = '# /// script\n# dependencies = ["httpx"]\n# ///\nimport httpx\n'
        _, warnings = self.lint_with("Run `python3 scripts/run.py <url>`.\n", script)
        self.assertIn("invoke it with `uv run`", "\n".join(warnings))
        self.assertEqual(([], []), self.lint_with("Run `uv run scripts/run.py <url>`.\n", script))
        self.assertEqual(([], []), self.lint_with(
            "Run `scripts/run.py <url>`. Do not run `python3 scripts/run.py`.\n", script))


class InventoryTests(unittest.TestCase):
    def test_collects_repo_skills_once_and_ranks_overlap(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            skills = repo / ".claude" / "skills"
            write_skill(skills, "write-email", "name: write-email\ndescription: Draft and polish email replies.")
            write_skill(skills, "trip-planner", "name: trip-planner\ndescription: Plan trips and itineraries.")
            (repo / ".agents").mkdir()
            (repo / ".agents" / "skills").symlink_to(skills)
            (repo / "AGENTS.md").write_text("# Manual\n", encoding="utf-8")
            for nested in ("docs", ".cache/fixture", "node_modules/pkg"):
                (repo / nested).mkdir(parents=True)
                (repo / nested / "AGENTS.md").write_text("# Nested\n", encoding="utf-8")
            found, manuals = inventory.collect(repo, include_global=False, home=repo)
            ranked = inventory.rank(found, "polish an email reply")
        self.assertEqual(["AGENTS.md", "docs/AGENTS.md"], manuals)
        self.assertEqual(2, len(found))
        self.assertEqual("write-email", ranked[0]["name"])
        self.assertGreater(ranked[0]["overlap"], ranked[1]["overlap"])
        self.assertIn("email", ranked[0]["shared_terms"])
        self.assertEqual(0.0, ranked[1]["overlap"])

    def test_finds_skills_in_a_skills_checkout_layout(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            write_skill(repo / "skills", "decide", "name: decide\ndescription: Make a hard choice.")
            write_skill(repo / "rarely-used", "teach", "name: teach\ndescription: Run a course.")
            found, _ = inventory.collect(repo, include_global=False, home=repo)
        self.assertEqual({"decide", "teach"}, {skill["name"] for skill in found})

    def test_short_and_long_forms_of_a_word_match(self):
        skills = [
            {"name": "skillsmith", "description": "Prove a skill with a blinded eval.", "path": "x", "scope": "repo"},
            {"name": "evaluate-condo", "description": "Evaluate a condo listing.", "path": "y", "scope": "repo"},
        ]
        ranked = {row["name"]: row["overlap"] for row in inventory.rank(skills, "eval prove")}
        self.assertEqual(1.0, ranked["skillsmith"])
        self.assertEqual(0.5, ranked["evaluate-condo"])


if __name__ == "__main__":
    unittest.main()
