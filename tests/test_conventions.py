import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "hooks" / "lib"))
import conventions  # noqa: E402
import globmatch  # noqa: E402


class CommitSubject(unittest.TestCase):
    def ok(self, s):
        self.assertIsNone(conventions.check_commit_subject(s), s)

    def bad(self, s, why=""):
        reason = conventions.check_commit_subject(s)
        self.assertIsNotNone(reason, s)
        self.assertIn(why, reason)

    def test_accepts(self):
        self.ok("feat(ports): ✨ ports can have a shape of their own")
        self.ok("fix: 🐛 the lockfile parses again")
        self.ok("chore: 🎉 first commit, new course")
        self.ok("refactor(core)!: ♻️ split the runtime")
        self.ok("docs(readme): 📝 install steps")
        self.ok("feat: 👩‍💻 joined emoji sequence")
        self.ok("fix: ⬆️ variation selector")
        self.ok("ci(release): 🔖 v1.2.0")

    def test_exempt(self):
        self.ok("Merge pull request #12 from org/feature/x")
        self.ok("Merge branch 'main' into feature/x")
        self.ok('Revert "feat: ✨ thing"')
        self.ok("fixup! feat: ✨ thing")

    def test_rejects(self):
        self.bad("World pages are documented", "Conventional Commits")
        self.bad("feat: add ports", "emoji")
        self.bad("feat: :sparkles: add ports", "shortcode")
        self.bad("feature: ✨ add ports", "not a Conventional Commits type")
        self.bad("feat:✨ add ports", "Conventional Commits")
        self.bad("feat: ✨", "followed by a space")
        self.bad("feat: ✨add", "followed by a space")
        self.bad("Feat: ✨ add", "Conventional Commits")

    def test_message_skips_comments_and_blank_lines(self):
        self.assertIsNone(conventions.check_commit_message("\n# comment\nfeat: ✨ x\n\nbody"))
        self.assertIsNotNone(conventions.check_commit_message("# c\nadd stuff\n"))
        self.assertIsNone(conventions.check_commit_message("# only comments\n"))


class BranchNames(unittest.TestCase):
    def test_accepts(self):
        for b in ["feature/port-shapes", "feat/x", "bugfix/lockfile", "fix/a-b", "hotfix/crash",
                  "release/1.6.0", "chore/node24-actions", "main", "master", "dependabot/npm/x-1.2"]:
            self.assertIsNone(conventions.check_branch(b), b)

    def test_rejects(self):
        for b in ["version/1.6", "docs/world-pages", "ci/pages-demo", "feature/foo/bar", "feature/Foo",
                  "feature/foo_bar", "feature/foo--bar", "feature/-x", "feature/1.2", "my-branch"]:
            self.assertIsNotNone(conventions.check_branch(b), b)


class Globs(unittest.TestCase):
    def test_globs(self):
        m = globmatch.matches
        self.assertTrue(m("lib/a.dart", "**/*.dart"))
        self.assertTrue(m("a.dart", "**/*.dart"))
        self.assertFalse(m("a.dart.txt", "**/*.dart"))
        self.assertTrue(m("src/x.tsx", "**/*.{ts,tsx}"))
        self.assertFalse(m("src/x.tsxx", "**/*.{ts,tsx}"))
        self.assertTrue(m(".github/workflows/ci.yml", ".github/workflows/**"))
        self.assertFalse(m("sub/.github/workflows/ci.yml", ".github/workflows/**"))
        self.assertTrue(m("pkg/test/a_test.dart", "**/test/**"))
        self.assertTrue(m("x/foo_test.go", "**/*_test.*"))
        self.assertTrue(m("a/b.test.ts", "**/*.{test,spec}.*"))
        self.assertFalse(m("lib/a/b.dart", "lib/*.dart"))
        self.assertTrue(m("tsconfig.base.json", "**/tsconfig*.json"))


if __name__ == "__main__":
    unittest.main()


class ProseEmoji(unittest.TestCase):
    def test_strict(self):
        from conventions import contains_emoji
        for yes in ("done ✅", "fast ⚡", "up ⬆️", "a 🎉 b", "warn ⚠️"):
            self.assertTrue(contains_emoji(yes), yes)
        for no in ("Actions → publish", "© 2026", "a ≤ b", "└── lib", "plain"):
            self.assertFalse(contains_emoji(no), no)
