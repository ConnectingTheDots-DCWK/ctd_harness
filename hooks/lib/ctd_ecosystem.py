"""ctd-ecosystem: the map of ConnectingTheDots projects and what depends on what.

  ctd-ecosystem show [name]   the whole map, or one project, its links and what a change reaches
  ctd-ecosystem check         compare the map with GitHub (through `gh`, read-only)

The map is context/ecosystem.json; the session-start hook adds the current
repository's part of it. `check` fails when a public repository is missing from
the map, a mapped one is gone, the archived state differs, a link's evidence
file no longer names the other side, or the map names a private repository.
Links whose evidence is the public site are listed as not checked.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

Gh = Callable[[List[str]], str]
Map = Dict[str, List[Dict[str, str]]]

ORG = "ConnectingTheDots-DCWK"
MAP_PATH = Path(__file__).resolve().parents[2] / "context" / "ecosystem.json"
MAX_BLOCK = 700  # chars a session may get about its own repository
EVERY = "*"
PUBLIC_SITE = "public-site"
NOT_REPOS = ("product", "external")  # kinds that are no repository of the organisation
KINDS = {
    "product": "a product", "library": "a library", "engine": "an engine", "binding": "a language binding",
    "distribution": "a releases repository", "docs": "documentation", "support": "a support repository",
    "tooling": "shared tooling", "fork": "a fork", "external": "outside the organisation",
}
# relation -> its phrase read from `to`: "<from> uses it" / "used by <from>"
RELATIONS = {
    "uses": "used by", "pins": "pinned by", "distributes": "distributed by", "documents": "documented by",
    "supports": "supported by", "monitors": "monitored by", "is part of": "includes",
}


class EcosystemError(Exception):
    pass


def validate(data: Any) -> List[str]:
    """Every structural problem of a map, offline."""
    if not isinstance(data, dict) or not isinstance(data.get("nodes"), list) or not isinstance(data.get("links"), list):
        return ["expected an object with `nodes` and `links` lists"]
    errors: List[str] = []
    ids = set()
    for i, node in enumerate(data["nodes"]):
        if not isinstance(node, dict) or not all(isinstance(node.get(k), str) and node[k] for k in ("id", "kind", "summary")):
            errors.append(f"node {i} needs id, kind and summary")
            continue
        if node["id"] in ids:
            errors.append(f"node {node['id']} is there twice")
        ids.add(node["id"])
        if node["kind"] not in KINDS:
            errors.append(f"node {node['id']}: unknown kind {node['kind']}")
    seen = set()
    for i, link in enumerate(data["links"]):
        fields = ("from", "to", "relation", "evidence", "impact")
        if not isinstance(link, dict) or not all(isinstance(link.get(k), str) and link[k] for k in fields):
            errors.append(f"link {i} needs {', '.join(fields)}")
            continue
        name = f"link {link['from']} -> {link['to']}"
        if link["from"] != EVERY and link["from"] not in ids:
            errors.append(f"{name}: {link['from']} is not a node")
        if link["to"] not in ids:
            errors.append(f"{name}: {link['to']} is not a node")
        if link["from"] == link["to"]:
            errors.append(f"{name}: joins a project to itself")
        if link["relation"] not in RELATIONS:
            errors.append(f"{name}: unknown relation {link['relation']}")
        if (link["from"], link["to"]) in seen:
            errors.append(f"{name} is there twice")
        seen.add((link["from"], link["to"]))
    return errors


def load(path: Path = MAP_PATH) -> Map:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise EcosystemError(f"cannot read {path}: {exc}") from exc
    errors = validate(data)
    if errors:
        raise EcosystemError(f"{path}: " + "; ".join(errors))
    return data


# ---------------------------------------------------------------- one project

def _grouped(links: List[Dict[str, str]], end: str) -> List[Tuple[str, str, List[str]]]:
    """Links as (relation, impact, names at `end`), those that say the same joined into one."""
    groups: Dict[Tuple[str, str], List[str]] = {}
    for link in links:
        name = "every repository" if link[end] == EVERY else link[end]
        groups.setdefault((link["relation"], link["impact"]), []).append(name)
    return [(relation, impact, names) for (relation, impact), names in groups.items()]


def describe(data: Map, name: str) -> Optional[str]:
    """A project in a few lines: what it is, what depends on it, what it depends on."""
    node = next((n for n in data["nodes"] if n["id"] == name), None)
    if node is None:
        return None
    status = f" ({node['status']})" if node.get("status") else ""
    lines = [f"{node['id']}: {KINDS[node['kind']]}{status}. {node['summary']}"]
    for relation, impact, names in _grouped([x for x in data["links"] if x["to"] == name], "from"):
        lines.append(f"- {RELATIONS[relation].capitalize()} {', '.join(names)}: {impact}.")
    for relation, impact, names in _grouped([x for x in data["links"] if x["from"] == name], "to"):
        lines.append(f"- {relation.capitalize()} {', '.join(names)}: {impact}.")
    return "\n".join(lines)


def repo_block(data: Map, repo: str) -> Optional[str]:
    """What a session in `repo` is told at its start; None for a repository not on the map."""
    if not any(n["id"] == repo and n["kind"] not in NOT_REPOS for n in data["nodes"]):
        return None
    text = f"## This repository\n\n{describe(data, repo)}"
    if any(link["to"] == repo for link in data["links"]):
        text += "\n\nWhen a change here reaches them, name each and its follow-up in the PR and the summary (ctd:organisation)."
    return text


# ---------------------------------------------------------------- check against GitHub

def mentions(text: str, name: str) -> bool:
    """`name` as a whole word: fl_nodes is not found in fl_nodes_v2."""
    return re.search(rf"(?<![\w-]){re.escape(name)}(?![\w-])", text) is not None


def check(data: Map, run: Gh) -> Tuple[List[str], List[str]]:
    """(errors, notes) of the map against the organisation on GitHub."""
    errors: List[str] = []
    notes: List[str] = []
    repos = json.loads(run(["repo", "list", ORG, "--limit", "1000", "--json", "name,visibility,isArchived,isFork"]))
    public = {r["name"]: r for r in repos if r["visibility"] == "PUBLIC"}
    private = [r["name"] for r in repos if r["visibility"] != "PUBLIC"]
    mapped = {n["id"]: n for n in data["nodes"] if n["kind"] not in NOT_REPOS}

    for name in sorted(set(public) - set(mapped)):
        errors.append(f"{name} is a public repository and not on the map")
    for name in sorted(set(mapped) - set(public)):
        errors.append(f"{name} is on the map and not a public repository")
    for name in sorted(set(mapped) & set(public)):
        node, repo = mapped[name], public[name]
        if (node.get("status") == "archived") != repo["isArchived"]:
            errors.append(f"{name}: archived on GitHub is {repo['isArchived']}, the map's status is {node.get('status', 'active')}")
        if (node["kind"] == "fork") != repo["isFork"]:
            errors.append(f"{name}: fork on GitHub is {repo['isFork']}, the map's kind is {node['kind']}")
    text = json.dumps(data, ensure_ascii=False)
    errors += [f"the map is public and names the private repository {name}" for name in private if mentions(text, name)]
    if not private:
        notes.append("no private repository is visible to this gh login, so private names were not checked")

    def holds(repo: str, link: Dict[str, str]) -> bool:
        try:
            body = run(["api", "-H", "Accept: application/vnd.github.raw",
                        f"repos/{ORG}/{repo}/contents/{link['evidence']}"])
        except subprocess.CalledProcessError as exc:
            if "HTTP 404" in (exc.stderr or ""):
                return False
            raise  # a failed request proves nothing about the link
        needle = "connectingthedots" if link["from"] == EVERY else link["to"]
        return mentions(body, needle)

    for link in data["links"]:
        name = f"{link['from']} -> {link['to']}"
        if link["evidence"] == PUBLIC_SITE:
            notes.append(f"not checked: {name} (from the public site)")
        elif link["from"] == EVERY:
            active = [r for r in sorted(public) if not public[r]["isArchived"] and not public[r]["isFork"]]
            notes += [f"{r} does not use {link['to']}: no mention in {link['evidence']}"
                      for r in active if r != link["to"] and not holds(r, link)]
        elif link["from"] in public and not holds(link["from"], link):
            errors.append(f"{name}: {link['evidence']} does not name {link['to']}")
    return errors, notes


def real_gh(args: List[str]) -> str:
    exe = shutil.which("gh")
    if exe is None:
        raise EcosystemError("the gh CLI is not on PATH; install it from https://cli.github.com and run `gh auth login`")
    proc = subprocess.run([exe, *args], capture_output=True, text=True, encoding="utf-8")
    if proc.returncode != 0:
        raise subprocess.CalledProcessError(proc.returncode, args, proc.stdout, proc.stderr)
    return proc.stdout


def main(argv: Optional[List[str]] = None, gh: Optional[Gh] = None, path: Path = MAP_PATH) -> int:
    ap = argparse.ArgumentParser(prog="ctd-ecosystem", description=(__doc__ or "").split("\n\n")[0])
    sub = ap.add_subparsers(dest="command", required=True)
    show = sub.add_parser("show", help="print the map, or one project and its links")
    show.add_argument("name", nargs="?", help="a repository or product, as the map writes it")
    sub.add_parser("check", help="compare the map with GitHub; read-only")
    try:
        ns = ap.parse_args(argv if argv is not None else sys.argv[1:])
    except SystemExit as exc:
        return 2 if exc.code else 0
    try:
        data = load(path)
        if ns.command == "show":
            names = [ns.name] if ns.name else [n["id"] for n in data["nodes"]]
            parts = [describe(data, name) for name in names]
            if parts == [None]:
                print(f"ctd-ecosystem: {ns.name} is not on the map", file=sys.stderr)
                return 1
            print("\n\n".join(p for p in parts if p))
            return 0
        errors, notes = check(data, gh or real_gh)
    except EcosystemError as exc:
        print(f"ctd-ecosystem: {exc}", file=sys.stderr)
        return 2
    except subprocess.CalledProcessError as exc:
        print(f"ctd-ecosystem: gh {' '.join(exc.cmd)} failed: {(exc.stderr or '').strip()}", file=sys.stderr)
        return 2
    for note in notes:
        print(f"note: {note}")
    for error in errors:
        print(f"error: {error}", file=sys.stderr)
    print(f"{len(errors)} errors, {len(notes)} notes")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
