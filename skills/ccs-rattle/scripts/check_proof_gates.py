#!/usr/bin/env python3
"""Fail when a Rattle workspace skips proofs or assumes unproved facts without a recorded exception.

Reads BUILD.bazel and BUILD files (it never runs Bazel). For each `rattle_*` rule it reports:
  proved           `proved` is anything but the literal True
  proves_on_build  anything but the literal True: `bazel build` can then pass with an open goal
  unproved, unproved_tests, axioms    each listed module or axiom
  foreign          `cc_deps` or `rust_deps`: the contracts of foreign functions are assumed
  join             a `rattle_join` rule: no verdict covers its result
  dynamic          `**kwargs`, `*args`, positional arguments after the name, or a rule that is aliased or
                   passed around instead of called, because these can hide any of the above
In each .bazelrc, and each file that it imports, it reports:
  flag             `checked=take` (accepts proofs checked elsewhere) and `--output_groups=code` (proves nothing)

Not seen, so review by hand: macros in .bzl files that call the rules, options on the command line or in
~/.bazelrc, and packages behind symbolic links or in folders named .git, node_modules or .agent-scratch.

ROOT must be the workspace root, because `%workspace%` in an import resolves to it. Run the script once for each
nested workspace.

Exceptions file, one per line (blank lines and # comments are ignored):
    KIND  PACKAGE:NAME  VALUE  OWNER  REASON...
    axioms  math/shapes:shapes  Prim.Axiom.lem  @team-proofs  classical reals, ADR-012
Copy KIND, target and VALUE from the output of this script.

Usage: check_proof_gates.py [--exceptions FILE] [ROOT]
Exit codes: 0 clean, 1 violations (including unused exceptions), 2 nothing to check, unreadable file or usage error.
"""

from __future__ import annotations

import argparse
import ast
import os
import re
import shlex
import sys
from pathlib import Path

LISTS = ("unproved", "unproved_tests", "axioms")
MUST_BE_TRUE = ("proved", "proves_on_build")
FOREIGN = ("cc_deps", "rust_deps")
COMMENT_RE = re.compile(r"(?:^|\s)#")
SKIPPED_DIRS = {".git", "node_modules", ".agent-scratch"}

Finding = tuple[str, str, str]


class GateError(Exception):
    """The input cannot be read, so no verdict is possible."""


def called_name(call: ast.Call) -> str:
    return call.func.id if isinstance(call.func, ast.Name) else getattr(call.func, "attr", "")


def loaded_rules(tree: ast.Module) -> dict[str, str]:
    """Maps each local name to the rattle_* rule that a load() binds to it."""
    rules = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and called_name(node) == "load":
            named = [(k.arg, k.value) for k in node.keywords if k.arg]
            plain = [(a.value, a) for a in node.args[1:] if isinstance(a, ast.Constant)]
            for local, value in named + plain:
                if isinstance(value, ast.Constant) and str(value.value).startswith("rattle_"):
                    rules[str(local)] = str(value.value)
    return rules


def check_call(call: ast.Call, rule: str, package: str) -> list[Finding]:
    keywords = {k.arg: k.value for k in call.keywords}
    name = keywords.get("name", call.args[0] if call.args else None)
    target = f"{package}:{name.value if isinstance(name, ast.Constant) else '?'}"
    found = []
    if None in keywords:
        found.append(("dynamic", target, "**kwargs"))
    if len(call.args) > 1 or any(isinstance(a, ast.Starred) for a in call.args):
        found.append(("dynamic", target, "positional"))
    if rule == "rattle_join":
        found.append(("join", target, "unverified"))
    for key in MUST_BE_TRUE:
        value = keywords.get(key)
        if value is not None and not (isinstance(value, ast.Constant) and value.value is True):
            is_false = isinstance(value, ast.Constant) and value.value is False
            found.append((key, target, "False" if is_false else "dynamic"))
    for key in FOREIGN:
        value = keywords.get(key)
        if value is not None and not (isinstance(value, ast.Constant) and value.value is None):
            found.append(("foreign", target, key))
    for key in LISTS:
        value = keywords.get(key)
        if value is None:
            continue
        if isinstance(value, ast.List) and all(isinstance(e, ast.Constant) for e in value.elts):
            found += [(key, target, str(e.value)) for e in value.elts]
        else:
            found.append((key, target, "dynamic"))
    return found


def scan_build(path: Path, package: str) -> tuple[int, list[Finding]]:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8-sig"))
    except (OSError, SyntaxError, UnicodeDecodeError, ValueError) as exc:
        raise GateError(f"{path}: {exc}") from exc
    rules = loaded_rules(tree)

    def rule_of(name: str) -> str:
        return rules.get(name, name if name.startswith("rattle_") else "")

    count, found, called = 0, [], set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and rule_of(called_name(node)):
            count += 1
            called.add(id(node.func))
            found += check_call(node, rule_of(called_name(node)), package)
    for node in ast.walk(tree):
        name = node.id if isinstance(node, ast.Name) else node.attr if isinstance(node, ast.Attribute) else ""
        if rule_of(name) and id(node) not in called:
            found.append(("dynamic", f"{package}:?", name))
    return count, found


def split_options(line: str) -> list[str]:
    """Splits a .bazelrc line into words. A comment starts at a # that begins a word outside quotes."""
    for comment in COMMENT_RE.finditer(line):
        try:
            return shlex.split(line[: comment.start()])
        except ValueError:
            continue  # this # is inside quotes
    return shlex.split(line)


def scan_bazelrc(path: Path, root: Path, seen: set[Path]) -> list[Finding]:
    real = path.resolve()
    if real in seen or not path.is_file():
        return []
    seen.add(real)
    try:
        text = path.read_text(encoding="utf-8", errors="replace").replace("\\\n", "")
        lines = [split_options(line) for line in text.splitlines()]
    except (OSError, ValueError) as exc:
        raise GateError(f"{path}: {exc}") from exc
    label = path.relative_to(root).as_posix() if path.is_relative_to(root) else str(path)
    found = []
    for words in lines:
        if len(words) == 2 and words[0] in ("import", "try-import"):
            found += scan_bazelrc(Path(words[1].replace("%workspace%", str(root))), root, seen)
        if any(word.endswith("checked=take") for word in words):
            found.append(("flag", label, "checked=take"))
        if any(word.startswith("--output_groups") and "code" in f"{word} {after}" for word, after in zip(words, words[1:] + [""])):
            found.append(("flag", label, "output_groups=code"))
    return found


def scan(root: Path) -> tuple[int, set[Finding]]:
    count, found, seen = 0, [], set()
    for folder, dirs, files in os.walk(root):  # does not follow links, so bazel-* output trees are skipped
        dirs[:] = sorted(d for d in dirs if d not in SKIPPED_DIRS)
        here = Path(folder)
        package = "" if here == root else here.relative_to(root).as_posix()
        # Bazel reads BUILD.bazel and ignores BUILD when both exist.
        build = next((f for f in ("BUILD.bazel", "BUILD") if f in files), None)
        if build:
            rules, more = scan_build(here / build, package)
            count += rules
            found += more
        for name in sorted(files):
            if name.endswith(".bazelrc"):
                found += scan_bazelrc(here / name, root, seen)
    return count, set(found)


def read_exceptions(path: Path) -> set[Finding]:
    allowed = set()
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as exc:
        raise GateError(f"{path}: {exc}") from exc
    for number, line in enumerate(lines, start=1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        fields = line.split(maxsplit=4)
        if len(fields) < 5:
            raise GateError(f"{path}:{number}: need KIND TARGET VALUE OWNER REASON")
        allowed.add((fields[0], fields[1], fields[2]))
    return allowed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("root", nargs="?", default=".", type=Path)
    parser.add_argument("--exceptions", type=Path, help="file of approved exceptions")
    args = parser.parse_args()
    root = args.root.resolve()
    if not root.is_dir():
        print(f"error: {args.root} is not a directory", file=sys.stderr)
        return 2
    try:
        allowed = read_exceptions(args.exceptions) if args.exceptions else set()
        count, found = scan(root)
    except GateError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    violations, unused = sorted(found - allowed), sorted(allowed - found)
    for kind, target, value in violations:
        print(f"not approved: {kind} {target} {value}")
    for kind, target, value in unused:
        print(f"unused exception, remove it: {kind} {target} {value}")
    if violations or unused:
        return 1
    if count == 0:
        print(f"error: no rattle_* rule found under {root}, so nothing was checked", file=sys.stderr)
        return 2
    print(f"OK: {count} rattle_* rule(s) read, {len(found)} approved exception(s). Macros in .bzl files are not checked.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
