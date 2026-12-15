import contextlib
import copy
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "hooks" / "lib"))
import ctd_ecosystem as eco  # noqa: E402

MAP = {
    "nodes": [
        {"id": "The App", "kind": "product", "summary": "An app."},
        {"id": "lib", "kind": "library", "summary": "A library."},
        {"id": "lib_v2", "kind": "library", "summary": "Its successor."},
        {"id": "tools", "kind": "tooling", "summary": "Tools."},
        {"id": "old", "kind": "support", "status": "archived", "summary": "Gone quiet."},
        {"id": "upstream", "kind": "fork", "summary": "A fork."},
    ],
    "links": [
        {"from": "The App", "to": "lib", "relation": "uses", "evidence": "public-site", "impact": "update it"},
        {"from": "lib_v2", "to": "lib", "relation": "uses", "evidence": "deps.txt", "impact": "update it"},
        {"from": "*", "to": "tools", "relation": "uses", "evidence": "settings.json", "impact": "it reaches them"},
    ],
}
REPOS = [
    {"name": "lib", "visibility": "PUBLIC", "isArchived": False, "isFork": False},
    {"name": "lib_v2", "visibility": "PUBLIC", "isArchived": False, "isFork": False},
    {"name": "tools", "visibility": "PUBLIC", "isArchived": False, "isFork": False},
    {"name": "old", "visibility": "PUBLIC", "isArchived": True, "isFork": False},
    {"name": "upstream", "visibility": "PUBLIC", "isArchived": False, "isFork": True},
    {"name": "secret_app", "visibility": "PRIVATE", "isArchived": False, "isFork": False},
]
FILES = {
    "lib_v2/contents/deps.txt": "needs lib 1.0",
    "lib/contents/settings.json": "ctd@connectingthedots",
    "lib_v2/contents/settings.json": "ctd@connectingthedots",
}


class FakeGh:
    def __init__(self, repos=None, files=None, stderr="gh: Not Found (HTTP 404)"):
        self.repos = copy.deepcopy(REPOS) if repos is None else repos
        self.files = dict(FILES) if files is None else files
        self.stderr = stderr

    def __call__(self, args):
        if args[:2] == ["repo", "list"]:
            return json.dumps(self.repos)
        path = args[-1].split(f"repos/{eco.ORG}/", 1)[1]
        if path not in self.files:
            raise subprocess.CalledProcessError(1, args, "", self.stderr)
        return self.files[path]


class TheMap(unittest.TestCase):
    """The file we ship, offline."""

    def test_is_valid(self):
        self.assertEqual(eco.validate(json.loads(eco.MAP_PATH.read_text(encoding="utf-8"))), [])

    def test_every_block_fits(self):
        data = eco.load()
        for node in data["nodes"]:
            self.assertLessEqual(len(eco.repo_block(data, node["id"]) or ""), eco.MAX_BLOCK, node["id"])


class Validate(unittest.TestCase):
    def broken(self, change):
        data = copy.deepcopy(MAP)
        change(data)
        return "\n".join(eco.validate(data))

    def test_good(self):
        self.assertEqual(eco.validate(MAP), [])

    def test_each_mistake_is_named(self):
        link = MAP["links"][0]
        for change, message in (
            (lambda d: d["nodes"].append(dict(d["nodes"][1])), "node lib is there twice"),
            (lambda d: d["nodes"][1].update(kind="gadget"), "unknown kind gadget"),
            (lambda d: d["nodes"][1].pop("summary"), "node 1 needs id, kind and summary"),
            (lambda d: d["links"].append({**link, "to": "gone"}), "gone is not a node"),
            (lambda d: d["links"].append({**link, "from": "lib"}), "joins a project to itself"),
            (lambda d: d["links"].append(dict(link)), "is there twice"),
            (lambda d: d["links"][0].update(relation="likes"), "unknown relation likes"),
            (lambda d: d["links"][0].pop("evidence"), "link 0 needs"),
        ):
            self.assertIn(message, self.broken(change))
        self.assertIn("`nodes` and `links`", eco.validate([])[0])


class Describe(unittest.TestCase):
    def test_both_directions_and_same_impact_joined(self):
        self.assertEqual(eco.describe(MAP, "lib"), "lib: a library. A library.\n- Used by The App, lib_v2: update it.")
        self.assertIn("- Uses lib: update it.", eco.describe(MAP, "lib_v2"))
        self.assertIn("Used by every repository", eco.describe(MAP, "tools"))

    def test_block_only_for_repositories(self):
        self.assertIn("name each and its follow-up", eco.repo_block(MAP, "lib"))
        self.assertNotIn("name each", eco.repo_block(MAP, "lib_v2"))  # nothing depends on it
        self.assertIsNone(eco.repo_block(MAP, "The App"))
        self.assertIsNone(eco.repo_block(MAP, "unknown"))


class Check(unittest.TestCase):
    def check(self, data=MAP, **gh):
        return eco.check(data, FakeGh(**gh))

    def test_in_step(self):
        errors, notes = self.check()
        self.assertEqual(errors, [])
        self.assertEqual(notes, ["not checked: The App -> lib (from the public site)"])

    def test_repository_missing_from_the_map(self):
        new = {"name": "new", "visibility": "PUBLIC", "isArchived": False, "isFork": False}
        self.assertIn("new is a public repository and not on the map", self.check(repos=REPOS + [new])[0])

    def test_mapped_repository_gone(self):
        errors, _ = self.check(repos=[r for r in REPOS if r["name"] != "upstream"])
        self.assertEqual(errors, ["upstream is on the map and not a public repository"])

    def test_archived_and_fork_state(self):
        repos = copy.deepcopy(REPOS)
        repos[0]["isArchived"] = True
        repos[4]["isFork"] = False
        errors = "\n".join(self.check(repos=repos)[0])
        self.assertIn("lib: archived on GitHub is True", errors)
        self.assertIn("upstream: fork on GitHub is False", errors)

    def test_stale_evidence(self):
        for text in ("needs nothing", "needs lib_v2 1.0"):  # a longer name is another project
            errors, _ = self.check(files={**FILES, "lib_v2/contents/deps.txt": text})
            self.assertEqual(errors, ["lib_v2 -> lib: deps.txt does not name lib"])
        files = {k: v for k, v in FILES.items() if not k.endswith("deps.txt")}
        self.assertEqual(self.check(files=files)[0], ["lib_v2 -> lib: deps.txt does not name lib"])

    def test_failed_request_is_not_stale_evidence(self):
        with self.assertRaises(subprocess.CalledProcessError):
            self.check(files={}, stderr="gh: API rate limit exceeded (HTTP 403)")

    def test_private_name(self):
        data = copy.deepcopy(MAP)
        data["nodes"][0]["summary"] = "Built from secret_app."
        self.assertEqual(self.check(data)[0], ["the map is public and names the private repository secret_app"])
        data["nodes"][0]["summary"] = "See secret_app_docs."
        self.assertEqual(self.check(data)[0], [])
        _, notes = self.check(repos=[r for r in REPOS if r["visibility"] == "PUBLIC"])
        self.assertTrue(any("private names were not checked" in n for n in notes))

    def test_repository_without_the_shared_tooling_is_a_note(self):
        errors, notes = self.check(files={k: v for k, v in FILES.items() if k != "lib/contents/settings.json"})
        self.assertEqual(errors, [])
        self.assertIn("lib does not use tools: no mention in settings.json", notes)


class Main(unittest.TestCase):
    def run_main(self, argv, data=MAP, gh=None):
        path = Path(tempfile.mkdtemp()) / "map.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = eco.main(argv, gh or FakeGh(), path)
        return code, out.getvalue(), err.getvalue()

    def test_show(self):
        self.assertEqual(self.run_main(["show", "lib"])[0], 0)
        self.assertIn("upstream: a fork", self.run_main(["show"])[1])
        code, _, err = self.run_main(["show", "nope"])
        self.assertEqual((code, "nope is not on the map" in err), (1, True))

    def test_check_exit_codes(self):
        self.assertEqual(self.run_main(["check"])[0], 0)
        self.assertEqual(self.run_main(["check"], gh=FakeGh(repos=REPOS[:2]))[0], 1)
        self.assertEqual(self.run_main(["check"], gh=FakeGh(files={}, stderr="HTTP 502"))[0], 2)
        self.assertEqual(self.run_main(["check"], data={"nodes": []})[0], 2)


if __name__ == "__main__":
    unittest.main()
