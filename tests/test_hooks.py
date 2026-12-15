from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOOKS = ROOT / "hooks" / "lib" / "ctd_hooks.py"


def make_project(tmp: Path, remote: str | None = "git@github.com:ConnectingTheDots-DCWK/demo.git",
                 settings: str | None = None) -> Path:
    proj = tmp / "proj"
    (proj / ".git").mkdir(parents=True)
    cfg = "[core]\n\tbare = false\n"
    if remote:
        cfg += f'[remote "origin"]\n\turl = {remote}\n'
    (proj / ".git" / "config").write_text(cfg, encoding="utf-8")
    if settings is not None:
        (proj / ".claude").mkdir()
        (proj / ".claude" / "settings.json").write_text(settings, encoding="utf-8")
    return proj


class HookRunner(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.data = self.tmp / "data"
        self.proj = make_project(self.tmp)

    def run_hook(self, mode, event, project=None, slot=None):
        project = project or self.proj
        env = {k: v for k, v in os.environ.items() if not k.startswith(("CTD_", "CLAUDE_"))}
        env.update(CLAUDE_PLUGIN_ROOT=str(ROOT), CLAUDE_PLUGIN_DATA=str(self.data), CLAUDE_PROJECT_DIR=str(project))
        event = {"session_id": "s1", "cwd": str(project), **event}
        argv = [sys.executable, str(HOOKS), mode] + ([str(slot)] if slot is not None else [])
        out = subprocess.run(argv, input=json.dumps(event),
                             capture_output=True, text=True, env=env, check=True)
        self.assertEqual(out.stderr, "")
        return json.loads(out.stdout) if out.stdout.strip() else None

    def context(self, result):
        return result["hookSpecificOutput"]["additionalContext"] if result else ""


class SessionStart(HookRunner):
    def test_core_in_org_repo(self):
        ctx = self.context(self.run_hook("session-start", {"source": "startup"}))
        self.assertIn("Conventional Commits", ctx)
        self.assertLessEqual(len(ctx), 10000)

    def test_silent_outside_org(self):
        other = make_project(self.tmp / "o", remote="https://github.com/someone/else.git")
        self.assertIsNone(self.run_hook("session-start", {"source": "startup"}, other))

    def test_fork_enabled_by_project_settings(self):
        fork = make_project(self.tmp / "f", remote="https://github.com/contributor/fl_panel.git",
                            settings='{"enabledPlugins": {"ctd@connectingthedots": true}}')
        self.assertIn("Conventional Commits", self.context(self.run_hook("session-start", {"source": "startup"}, fork)))


class RepositoryBlock(HookRunner):
    def start(self, project, source="startup"):
        return self.context(self.run_hook("session-start", {"source": source}, project))

    def project(self, url, settings=None):
        return make_project(Path(tempfile.mkdtemp(dir=self.tmp)), remote=url, settings=settings)

    def test_names_what_depends_on_the_repository(self):
        for url in ("git@github.com:ConnectingTheDots-DCWK/fl_nodes_v2.git",
                    "https://github.com/ConnectingTheDots-DCWK/fl_nodes_v2",
                    "https://github.com/ConnectingTheDots-DCWK/fl_nodes_v2.git"):
            ctx = self.start(self.project(url))
            self.assertIn("Conventional Commits", ctx)
            self.assertIn("Used by Ripple Effect", ctx)

    def test_again_after_compaction(self):
        proj = self.project("git@github.com:ConnectingTheDots-DCWK/fl_nodes_v2.git")
        self.assertIn("## This repository", self.start(proj))
        self.assertIn("## This repository", self.start(proj, "compact"))

    def test_fork_gets_the_block_of_its_parent(self):
        fork = self.project("https://github.com/contributor/fl_panel.git",
                            '{"enabledPlugins": {"ctd@connectingthedots": true}}')
        self.assertIn("fl_panel: a library", self.start(fork))

    def test_origin_decides_not_another_remote(self):
        proj = self.project("git@github.com:ConnectingTheDots-DCWK/fl_panel.git")
        with (proj / ".git" / "config").open("a", encoding="utf-8") as f:
            f.write('[remote "other"]\n\turl = git@github.com:ConnectingTheDots-DCWK/saturn.git\n')
        self.assertIn("fl_panel: a library", self.start(proj))

    def test_repository_not_on_the_map_gets_the_core_only(self):
        ctx = self.start(self.project("git@github.com:ConnectingTheDots-DCWK/demo.git"))
        self.assertIn("Conventional Commits", ctx)
        self.assertNotIn("## This repository", ctx)

    def test_broken_map_keeps_the_core_and_says_so(self):
        root = self.tmp / "plugin"
        (root / "context").mkdir(parents=True)
        (root / "context" / "core.md").write_text("the core", encoding="utf-8")
        (root / "context" / "ecosystem.json").write_text("{", encoding="utf-8")
        proj = self.project("git@github.com:ConnectingTheDots-DCWK/fl_panel.git")
        env = {k: v for k, v in os.environ.items() if not k.startswith(("CTD_", "CLAUDE_"))}
        env.update(CLAUDE_PLUGIN_ROOT=str(root), CLAUDE_PLUGIN_DATA=str(self.data), CLAUDE_PROJECT_DIR=str(proj))
        out = subprocess.run([sys.executable, str(HOOKS), "session-start"], input='{"source": "startup"}',
                             capture_output=True, text=True, env=env, check=True)
        self.assertEqual(self.context(json.loads(out.stdout)), "the core")
        self.assertIn("ecosystem.json", out.stderr)


class PostToolUse(HookRunner):
    def read(self, path, session="s1"):
        """Runs every slot, as hooks.json registers them, and merges what they add."""
        event = {"session_id": session, "tool_name": "Read", "tool_input": {"file_path": str(self.proj / path)}}
        texts = []
        for slot in range(3):
            r = self.run_hook("post-tool-use", event, slot=slot)
            if r:
                ctx = r["hookSpecificOutput"]["additionalContext"]
                self.assertLessEqual(len(ctx), 10000)
                texts.append(ctx)
        return {"hookSpecificOutput": {"additionalContext": "\n\n".join(texts)}} if texts else None

    def test_rule_once_per_session_then_again_after_compact(self):
        first = self.context(self.read("lib/a.dart"))
        self.assertIn("[ctd:lang-dart]", first)
        self.assertIsNone(self.read("lib/b.dart"))
        self.assertIn("[ctd:lang-dart]", self.context(self.read("lib/b.dart", session="s2")))
        self.run_hook("session-start", {"source": "compact"})
        self.assertIn("[ctd:lang-dart]", self.context(self.read("lib/c.dart")))

    def test_no_rule_for_unmatched_file(self):
        self.assertIsNone(self.read("notes.txt"))

    def test_several_rules_at_once(self):
        (self.proj / "pubspec.yaml").write_text("dependencies:\n  flutter:\n    sdk: flutter\n", encoding="utf-8")
        ctx = self.context(self.read("test/a_test.dart"))
        for rule in ("lang-dart", "lang-flutter", "testing"):
            self.assertIn(f"[ctd:{rule}]", ctx)

    def test_docs_rule_only_for_site_pages(self):
        ctx = self.context(self.read("docs/src/content/docs/how-to/install.mdx"))
        self.assertIn("[ctd:docs-pages]", ctx)
        self.assertIn("[ctd:lang-web-ts]", ctx)
        self.assertNotIn("[ctd:docs-pages]", self.context(self.read("docs/adrs/a-decision.md")) or "")

    def test_every_rule_fits_one_output(self):
        for rule in json.loads((ROOT / "rules" / "index.json").read_text(encoding="utf-8"))["rules"]:
            self.assertLess(len((ROOT / "rules" / rule["file"]).read_text(encoding="utf-8")), 9000, rule["id"])

    def test_flutter_rule_needs_flutter_pubspec(self):
        (self.proj / "pure").mkdir()
        (self.proj / "pure" / "pubspec.yaml").write_text("name: pure\n", encoding="utf-8")
        (self.proj / "app" / "lib").mkdir(parents=True)
        (self.proj / "app" / "pubspec.yaml").write_text("dependencies:\n  flutter:\n    sdk: flutter\n", encoding="utf-8")
        self.assertNotIn("[ctd:lang-flutter]", self.context(self.read("pure/lib/a.dart")))
        self.assertIn("[ctd:lang-flutter]", self.context(self.read("app/lib/main.dart")))

    def test_silent_outside_org(self):
        other = make_project(self.tmp / "o", remote=None)
        self.assertIsNone(self.run_hook("post-tool-use", {"tool_name": "Read",
                                                          "tool_input": {"file_path": str(other / "a.dart")}}, other))


class Guard(HookRunner):
    def bash(self, cmd, project=None):
        r = self.run_hook("pre-tool-use", {"tool_name": "Bash", "tool_input": {"command": cmd}}, project)
        return r["hookSpecificOutput"]["permissionDecisionReason"] if r else None

    def test_commit_messages(self):
        self.assertIsNone(self.bash('git commit -m "feat(x): ✨ add it"'))
        self.assertIsNotNone(self.bash('git commit -m "add it"'))
        self.assertIsNotNone(self.bash("git add . && git commit -am 'add it'"))
        self.assertIsNotNone(self.bash('cd sub && git -C . commit --message="wip"'))
        self.assertIsNone(self.bash("git commit --amend --no-edit"))
        self.assertIsNone(self.bash('git commit -m "$(date)"'))  # dynamic: left to the git hook
        heredoc = "git commit -m \"$(cat <<'EOF'\n{}\n\nCo-Authored-By: X\nEOF\n)\""
        self.assertIsNone(self.bash(heredoc.format("fix: 🐛 it works")))
        self.assertIsNotNone(self.bash(heredoc.format("It works now")))
        self.assertIsNotNone(self.bash('git status\ngit commit -m "nope"'))

    def test_commit_message_file(self):
        (self.proj / "msg.txt").write_text("bad subject\n", encoding="utf-8")
        self.assertIsNotNone(self.bash("git commit -F msg.txt"))

    def test_branches(self):
        self.assertIsNone(self.bash("git switch -c feature/port-shapes"))
        self.assertIsNotNone(self.bash("git checkout -b version/1.6"))
        self.assertIsNotNone(self.bash("git branch Fix_Thing"))
        self.assertIsNone(self.bash("git branch -d version/1.6"))
        self.assertIsNotNone(self.bash("git branch -m old feature/foo/bar"))
        self.assertIsNone(self.bash("git worktree add -b release/1.7.0 ../wt"))

    def test_env_files(self):
        self.assertIsNotNone(self.bash("git add .env"))
        self.assertIsNotNone(self.bash("git add config/.env.local"))
        self.assertIsNone(self.bash("git add .env.example src/env.ts"))

    def test_rm_dart_build_dirs(self):
        (self.proj / "pkg").mkdir()
        (self.proj / "pkg" / "pubspec.yaml").write_text("name: pkg\n", encoding="utf-8")
        self.assertIsNotNone(self.bash("cd pkg && rm -rf build"))
        self.assertIsNotNone(self.bash("rm -rf pkg/build/"))
        self.assertIsNotNone(self.bash("rm -r -f pkg/.dart_tool"))
        self.assertIsNone(self.bash("rm -rf build"))  # project root has no pubspec.yaml
        self.assertIsNone(self.bash("rm pkg/build"))  # not recursive
        self.assertIsNone(self.bash("rm -rf pkg/build/web"))

    def test_non_git_and_outside_org(self):
        self.assertIsNone(self.bash('echo "git commit -m nope"'))
        other = make_project(self.tmp / "o", remote="https://gitlab.com/x/y.git")
        self.assertIsNone(self.bash('git commit -m "anything"', other))


if __name__ == "__main__":
    unittest.main()
