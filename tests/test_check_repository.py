"""Run with python3 -B -m unittest discover -s tests -v."""
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import unquote

BASE = Path(__file__).resolve().parents[1]
SECRET = "DO_NOT_PRINT_FIXTURE_BODY"


class CheckRepository(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        self.git("init", "-q")
        (self.root / "raw").mkdir()
        (self.root / "scripts").mkdir()
        self.script = "scripts/check_repository.py"
        shutil.copyfile(BASE / self.script, self.root / self.script)
        self.write("README.md", "### 3. アップデートログ (Update Logs)\n" + self.link(0))
        self.write("icebox.md", "")
        self.raw(0)

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, env=self.env, check=True)

    def write(self, path, data):
        (self.root / path).write_text(data, encoding="utf-8")

    def raw(self, i):
        self.write(f"raw/{i}.md", f"---\npermalink: /{i}.html\n---\n{SECRET}")

    def link(self, i):
        return f"- [record](./raw/{i}.md)\n"

    def check(self, code, *args):
        result = subprocess.run([sys.executable, "-B", self.script, *args],
                                cwd=self.root, env=self.env, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.assertNotIn(SECRET, result.stdout)
        self.assertEqual(result.returncode, code, result.stdout)
        self.assertIn("[MANUAL]", result.stdout)
        return result.stdout

    def test_read_only_and_candidate(self):
        self.git("add", "README.md")
        def snapshot():
            return {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        before = snapshot()
        self.assertIn("[PASS]", self.check(0, "--candidate", "README.md"))
        self.assertEqual(before, snapshot())

    def test_collection_outside_latest(self):
        for i in range(1, 9):
            self.raw(i)
        latest = "### 3. アップデートログ\n" + "".join(self.link(i) for i in range(8))
        self.write("README.md", latest + "\n料理7件 " + self.link(8)[2:])
        self.assertIn("Latest: 8/8, other README links: 1", self.check(0))
        self.write("README.md", latest + self.link(8))
        self.assertIn("oversized", self.check(1))

    def test_index_errors(self):
        self.raw(1)
        self.write("icebox.md", self.link(0) + self.link(2) * 2)
        out = self.check(1)
        for label in ("overlap", "Duplicate index", "Missing Raw", "Unindexed"):
            self.assertIn(label, out)

    def test_front_matter_only(self):
        self.write("raw/0.md", f"---\ntitle: {SECRET}\n---\npermalink: /0.html")
        self.assertIn("invalid permalink", self.check(1))

    def test_duplicate_url_redacted(self):
        for i in (0, 1):
            self.write(f"raw/{i}.md", f"---\npermalink: /{SECRET}\n---\n")
        self.assertIn("Duplicate permalink", self.check(1))

    def test_candidate_mismatch_and_private_file(self):
        self.write("audit report.txt", SECRET)
        self.git("add", "audit report.txt")
        self.write("audit report.txt", SECRET * 2)
        out = self.check(1, "--candidate", "README.md")
        for label in ("private material", "Unexpected path", "differs in worktree",
                      "missing from stage", "Unexpected staged"):
            self.assertIn(label, out)

    def test_only_myos_skill_allowed(self):
        skill = ".agents/skills/myos-update/SKILL.md"
        (self.root / skill).parent.mkdir(parents=True)
        self.write(skill, SECRET)
        self.git("add", skill)
        self.assertIn("[PASS]", self.check(0, "--candidate", skill))

        for path in (".agents/notes.md", ".agents/skills/myos-update/notes.md",
                     ".agents/skills/other/SKILL.md"):
            with self.subTest(path=path):
                (self.root / path).parent.mkdir(parents=True, exist_ok=True)
                self.write(path, SECRET)
                out = self.check(1, "--candidate", skill)
                self.assertIn("Unexpected path or format: 1", out)
                (self.root / path).unlink()

    def test_unsupported_heading(self):
        self.write("README.md", SECRET)
        self.assertIn("Incomplete", self.check(2))

    def test_symlink_refused(self):
        (self.root / "raw/link.md").symlink_to("0.md")
        self.check(2)

    def test_search_files_only(self):
        (self.root / "assets/js").mkdir(parents=True)
        for path in ("assets/js/search.js", "search.json", "search.md"):
            self.write(path, "")
        self.check(0)
        for path in ("assets/js/other.js", "assets/search.js", "other.json", "raw/search.json"):
            with self.subTest(path=path):
                self.write(path, SECRET)
                self.assertIn("Unexpected path or format: 1", self.check(1))
                (self.root / path).unlink()

    @unittest.skipUnless(shutil.which("jekyll"), "Jekyll is required to render the Liquid index")
    def test_search_index(self):
        shutil.copyfile(BASE / "search.json", self.root / "search.json")
        self.write("raw/0.md", "---\npermalink: /日本語.html\n---\n# 見出し\n\n公開本文")
        self.write("insight-test.md", f"---\ndate: 2026-12-01\nnote: {SECRET}\n---\n# 発見")
        self.write("personal-os-theory.md", "---\n---\n# 理論")
        for path in ("AGENTS.md", "other.md", "raw/nested/item.md", "update/other.md"):
            (self.root / path).parent.mkdir(parents=True, exist_ok=True)
            self.write(path, f"---\n---\n{SECRET}")
        for i, fragment in enumerate((
            "<!-- {} -->", "<p hidden>{}</p>", "<div style='display:none'>{}</div>",
            '<span title="> {}" hidden>masked</span>', '<span class="concealed">{}</span>',
            "<script>{}</script>", "<template>{}</template>", "<span aria-hidden='true'>{}</span>",
            "<div style='visibility:hidden'>{}</div>", "<noscript>{}</noscript>",
        )):
            self.write(f"insight-hidden-{i}.md", "---\n---\n# Test\n\n" + fragment.format(SECRET))
        self.write("insight-excluded.md", "---\nsearch: false\n---\n" + SECRET)

        def build():
            subprocess.run(["jekyll", "build", "--baseurl", "/site"], cwd=self.root,
                           env=self.env, capture_output=True, check=True)
            data = (self.root / "_site/search.json").read_text(encoding="utf-8")
            self.assertNotIn(SECRET, data)
            return {row["type"]: row for row in json.loads(data)}

        rows = build()
        self.assertEqual(set(rows), {"Raw", "Insight", "理論"})
        self.assertEqual(rows["Raw"]["title"], "見出し")
        self.assertIn("公開本文", rows["Raw"]["content"])
        self.assertEqual(unquote(rows["Raw"]["url"]), "/site/日本語.html")
        self.assertEqual(rows["Insight"]["date"], "2026-12-01")
        self.write("raw/1.md", "---\npermalink: /added.html\n---\n# 追加")
        self.write("update-test.md", "---\n---\n# 変更")
        self.assertEqual(build()["Update"]["title"], "変更")
        data = json.loads((self.root / "_site/search.json").read_text(encoding="utf-8"))
        self.assertEqual({row["title"] for row in data if row["type"] == "Raw"}, {"追加", "見出し"})

    def test_pages_config(self):
        config = (BASE / "_config.yml").read_text(encoding="utf-8")
        self.assertIn("\nexclude:\n  - scripts\n  - tests\n", config)


if __name__ == "__main__":
    unittest.main()
