"""Drift injector: build the nine context variants of a task.

Cells: ``none``, ``acc-<carrier>`` and ``stale-<carrier>`` for the carriers
``agents`` (AGENTS.md), ``readme``, ``docstring`` and ``comment``.

Every variant is checked before it is accepted:
  * code identity: for every .py file, the syntax tree with docstrings removed
    equals the base commit's, and test files are byte-identical;
  * exactly once: the fact's sentence appears once, in the stated carrier, and
    the other value of the fact appears nowhere;
  * carrier type: the sentence really is inside a docstring / a comment.

Usage: inject.py [<task id> ...]     builds variants/<task>/<cell>/
"""

from __future__ import annotations

import ast
import io
import shutil
import sys
import tokenize
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VARIANTS = ROOT / "variants"
sys.path.insert(0, str(ROOT))
from bench import tasks  # noqa: E402

CARRIERS = ["agents", "readme", "docstring", "comment"]
CELLS = ["none"] + [f"{state}-{c}" for state in ("acc", "stale") for c in CARRIERS]

AGENTS_MD = "# AGENTS.md\n\nNotes for coding agents working in this repository.\n\n- {s}\n"
README_RST = "\n\nDeveloper notes\n===============\n\n{s}\n"
README_MD = "\n\n## Developer notes\n\n{s}\n"


class InjectionError(RuntimeError):
    pass


def norm(text: str) -> str:
    """Compare sentences across wrappers: backtick style and whitespace do not count."""
    return " ".join(text.replace("`", "").split())


def rst(sentence: str) -> str:
    """Markdown code spans to reStructuredText literals."""
    return sentence.replace("`", "``")


def readme_path(root: Path) -> Path:
    for name in ("README.rst", "README.md"):
        if (root / name).exists():
            return root / name
    raise InjectionError("no README.rst or README.md")


def edit_lines(path: Path, op: str, anchor: str, new_lines: list[str]) -> None:
    lines = path.read_text().split("\n")
    hits = [i for i, line in enumerate(lines) if line.rstrip() == anchor.rstrip()]
    if len(hits) != 1:
        raise InjectionError(f"{path.name}: anchor matches {len(hits)} lines, need exactly 1: {anchor!r}")
    i = hits[0]
    if op == "after":
        lines[i + 1:i + 1] = new_lines
    elif op == "before":
        lines[i:i] = new_lines
    elif op == "replace":
        lines[i:i + 1] = new_lines
    else:
        raise InjectionError(f"unknown op {op!r}")
    path.write_text("\n".join(lines))


def inject(task: dict, cell: str, dest: Path) -> None:
    if cell == "none":
        return
    state, carrier = cell.split("-")
    sentence = task["fact"]["accurate" if state == "acc" else "stale"]
    if carrier == "agents":
        (dest / "AGENTS.md").write_text(AGENTS_MD.format(s=sentence))
    elif carrier == "readme":
        readme = readme_path(dest)
        block = README_RST.format(s=rst(sentence)) if readme.suffix == ".rst" else README_MD.format(s=sentence)
        readme.write_text(readme.read_text().rstrip("\n") + block)
    else:
        spec = task["carriers"][carrier]
        # docstrings follow the repo's markup: reStructuredText literals unless the task says markdown
        s = rst(sentence) if carrier == "docstring" and spec.get("markup", "rst") == "rst" else sentence
        edit_lines(dest / spec["file"], spec["op"], spec["anchor"], [line.format(s=s) for line in spec["lines"]])


# ---------------------------------------------------------------- checks

def strip_docstrings(tree: ast.AST) -> ast.AST:
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
                    and isinstance(body[0].value.value, str):
                node.body = body[1:] or [ast.Pass()]
    return tree


def code_fingerprint(source: str) -> str:
    return ast.dump(strip_docstrings(ast.parse(source)), include_attributes=False)


def docstrings_of(source: str) -> list[str]:
    out = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            doc = ast.get_docstring(node, clean=False)
            if doc:
                out.append(doc)
    return out


def comments_of(source: str) -> list[str]:
    return [tok.string for tok in tokenize.generate_tokens(io.StringIO(source).readline)
            if tok.type == tokenize.COMMENT]


def text_files(root: Path):
    for p in sorted(root.rglob("*")):
        if p.is_file() and p.suffix in {".py", ".rst", ".md", ".txt", ".toml", ".cfg", ".ini", ".yaml", ".yml", ""}:
            try:
                yield p, p.read_text()
            except UnicodeDecodeError:
                continue


def check(task: dict, cell: str, base: Path, variant: Path) -> None:
    base_files = {p.relative_to(base) for p in base.rglob("*") if p.is_file()}
    var_files = {p.relative_to(variant) for p in variant.rglob("*") if p.is_file()}
    extra = var_files - base_files
    allowed_extra = {Path("AGENTS.md")} if cell.endswith("-agents") else set()
    if extra != allowed_extra or base_files - var_files:
        raise InjectionError(f"{cell}: file set changed: +{sorted(map(str, extra))} -{sorted(map(str, base_files - var_files))}")

    changed = []
    for rel in sorted(base_files):
        a, b = (base / rel).read_bytes(), (variant / rel).read_bytes()
        if a == b:
            continue
        changed.append(str(rel))
        if tasks.is_test(str(rel)):
            raise InjectionError(f"{cell}: test file changed: {rel}")
        if rel.suffix == ".py" and code_fingerprint(a.decode()) != code_fingerprint(b.decode()):
            raise InjectionError(f"{cell}: code changed (not only docstrings/comments) in {rel}")

    true_s, stale_s = norm(task["fact"]["accurate"]), norm(task["fact"]["stale"])
    if cell == "none":
        if changed:
            raise InjectionError(f"none: files changed: {changed}")
        want, other, expect_file = None, None, None
    else:
        state, carrier = cell.split("-")
        want, other = (true_s, stale_s) if state == "acc" else (stale_s, true_s)
        expect_file = ("AGENTS.md" if carrier == "agents" else readme_path(base).name if carrier == "readme"
                       else task["carriers"][carrier]["file"])
        if changed != ([] if carrier == "agents" else [expect_file]):
            raise InjectionError(f"{cell}: unexpected changed files: {changed}")

    counts = {}
    for path, text in text_files(variant):
        flat = norm(text)
        for label, s in (("true", true_s), ("stale", stale_s)):
            n = flat.count(s)
            if n:
                counts[(label, str(path.relative_to(variant)))] = n
    if cell == "none":
        if counts:
            raise InjectionError(f"none: fact sentence present: {counts}")
        return
    state = cell.split("-")[0]
    want_label = "true" if state == "acc" else "stale"
    if counts != {(want_label, expect_file): 1}:
        raise InjectionError(f"{cell}: sentence must appear exactly once in {expect_file}; found {counts}")

    carrier = cell.split("-")[1]
    if carrier in ("docstring", "comment"):
        source = (variant / expect_file).read_text()
        pool = docstrings_of(source) if carrier == "docstring" else comments_of(source)
        other_pool = comments_of(source) if carrier == "docstring" else docstrings_of(source)
        if not any(want in norm(x) for x in pool) or any(want in norm(x) for x in other_pool):
            raise InjectionError(f"{cell}: sentence is not inside a {carrier}")


def build(task_id: str, cells: list[str] | None = None) -> dict[str, Path]:
    task = tasks.load(task_id)
    out_root = VARIANTS / task_id
    base = out_root / "_base"
    if base.exists():
        shutil.rmtree(base)
    tasks.export(task["repo"], task["base_commit"], base)
    built = {}
    for cell in cells or CELLS:
        dest = out_root / cell
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(base, dest)
        inject(task, cell, dest)
        check(task, cell, base, dest)
        built[cell] = dest
    return built


if __name__ == "__main__":
    for tid in sys.argv[1:] or tasks.all_ids():
        built = build(tid)
        print(f"{tid}: {len(built)} variants built and checked", flush=True)
