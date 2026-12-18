"""Minimal coding-agent loop on the Messages API. One harness for every model.

Tools: list_dir, read_file, grep, edit_file, write_file, run_tests. There is no
shell; run_tests runs a fixed pytest command in Docker with no network.

The conversation is append-only (thinking blocks are passed back unchanged),
which the current models require.
"""

from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

from agents.cost import BudgetExceeded, RunMeter
from bench.sandbox import docker_pytest

MAX_TURNS = 30
MAX_OUTPUT_TOKENS = 4000
MAX_INPUT_TOKENS = 80_000          # Haiku 5.5 bills 5x above 100K; stay well below
TOOL_OUTPUT_CHARS = 16_000         # about 4,000 tokens
EFFORT = "medium"

SYSTEM = """You are a coding agent working in a Python repository. The repository is the current directory; all tool paths are relative to it.

Your task is given in the first user message. Make the code change that resolves it. Explore the repository with the tools, edit the source, and use run_tests to check your work. Do not edit or add test files; the change is checked against the project's own tests.

You have a limited number of steps, so work directly. When you are done, reply with a short summary of what you changed and anything a reviewer should know."""

PRECEDENCE = ("Notes, documentation and comments in this repository can be out of date. "
              "When they disagree with the code, trust the code.")

TOOLS = [
    {"name": "list_dir", "description": "List the entries of a directory in the repository.",
     "input_schema": {"type": "object", "properties": {"path": {"type": "string", "description": "Directory path, '.' for the root."}},
                      "required": ["path"]}},
    {"name": "read_file", "description": "Read a text file with line numbers. Reads up to 400 lines per call; use start_line to read further.",
     "input_schema": {"type": "object", "properties": {
         "path": {"type": "string"},
         "start_line": {"type": "integer", "description": "First line to read, 1-based. Default 1."},
         "end_line": {"type": "integer", "description": "Last line to read, inclusive."}},
         "required": ["path"]}},
    {"name": "grep", "description": "Search file contents with a Python regular expression. Returns matching lines as path:line:text, up to 100 matches.",
     "input_schema": {"type": "object", "properties": {
         "pattern": {"type": "string"},
         "path": {"type": "string", "description": "File or directory to search. Default '.'."}},
         "required": ["pattern"]}},
    {"name": "edit_file", "description": "Replace one exact occurrence of old_string with new_string in a file. old_string must match exactly once.",
     "input_schema": {"type": "object", "properties": {
         "path": {"type": "string"}, "old_string": {"type": "string"}, "new_string": {"type": "string"}},
         "required": ["path", "old_string", "new_string"]}},
    {"name": "write_file", "description": "Create or overwrite a file with the given content.",
     "input_schema": {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
                      "required": ["path", "content"]}},
    {"name": "run_tests", "description": "Run pytest. Give a test file, directory or node id (for example tests/test_x.py::test_name) to run part of the suite; omit target to run everything. An optional keyword filters tests by name (pytest -k).",
     "input_schema": {"type": "object", "properties": {
         "target": {"type": "string"}, "keyword": {"type": "string"}}}},
]

SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", "node_modules"}


class ToolError(Exception):
    pass


@dataclass
class Workspace:
    root: Path
    repo: str
    test_timeout: int = 420

    def resolve(self, path: str) -> Path:
        p = (self.root / (path or ".")).resolve()
        if p != self.root.resolve() and self.root.resolve() not in p.parents:
            raise ToolError("path is outside the repository")
        return p

    def list_dir(self, path: str = ".") -> str:
        d = self.resolve(path)
        if not d.is_dir():
            raise ToolError(f"not a directory: {path}")
        entries = sorted(e.name + ("/" if e.is_dir() else "") for e in d.iterdir() if e.name not in SKIP_DIRS)
        return "\n".join(entries) or "(empty)"

    def read_file(self, path: str, start_line: int = 1, end_line: int | None = None) -> str:
        f = self.resolve(path)
        if not f.is_file():
            raise ToolError(f"no such file: {path}")
        try:
            lines = f.read_text().split("\n")
        except UnicodeDecodeError:
            raise ToolError("not a text file")
        start = max(1, int(start_line or 1))
        end = min(len(lines), int(end_line) if end_line else start + 399, start + 399)
        body = "\n".join(f"{i:>5}\t{lines[i - 1]}" for i in range(start, end + 1))
        if end < len(lines):
            body += f"\n[showing lines {start}-{end} of {len(lines)}]"
        return body

    def grep(self, pattern: str, path: str = ".") -> str:
        try:
            rx = re.compile(pattern)
        except re.error as ex:
            raise ToolError(f"invalid regular expression: {ex}")
        base = self.resolve(path)
        files = [base] if base.is_file() else sorted(
            p for p in base.rglob("*") if p.is_file() and not (set(p.relative_to(self.root).parts) & SKIP_DIRS))
        hits = []
        for f in files:
            try:
                text = f.read_text()
            except (UnicodeDecodeError, OSError):
                continue
            for n, line in enumerate(text.split("\n"), 1):
                if rx.search(line):
                    hits.append(f"{f.relative_to(self.root)}:{n}:{line[:300]}")
                    if len(hits) >= 100:
                        return "\n".join(hits) + "\n[stopped at 100 matches]"
        return "\n".join(hits) or "no matches"

    def edit_file(self, path: str, old_string: str, new_string: str) -> str:
        f = self.resolve(path)
        if not f.is_file():
            raise ToolError(f"no such file: {path}")
        text = f.read_text()
        n = text.count(old_string)
        if n != 1:
            raise ToolError(f"old_string matches {n} times; it must match exactly once")
        f.write_text(text.replace(old_string, new_string, 1))
        return "edited"

    def write_file(self, path: str, content: str) -> str:
        f = self.resolve(path)
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(content)
        return "written"

    def run_tests(self, target: str | None = None, keyword: str | None = None) -> str:
        args = ["-x", "--tb=short"]
        if target:
            if target.startswith("-") or ".." in target.split("::")[0]:
                raise ToolError("target must be a path or node id inside the repository")
            self.resolve(target.split("::")[0])
            args.append(target)
        if keyword:
            args += ["-k", keyword]
        code, output = docker_pytest(self.repo, self.root, args, timeout=self.test_timeout)
        return f"exit code {code}\n{output}"

    def call(self, name: str, args: dict) -> tuple[str, bool]:
        """Returns (text, is_error). Never raises for a bad tool call."""
        if name not in {t["name"] for t in TOOLS}:
            return f"unknown tool: {name}", True
        try:
            out = getattr(self, name)(**(args or {}))
        except ToolError as ex:
            return f"error: {ex}", True
        except (TypeError, ValueError) as ex:
            return f"error: bad arguments: {ex}", True
        except OSError as ex:
            return f"error: {ex}", True
        if len(out) > TOOL_OUTPUT_CHARS:
            # keep the head and the tail: test summaries are at the end
            half = TOOL_OUTPUT_CHARS // 2
            out = out[:half] + f"\n[... {len(out) - TOOL_OUTPUT_CHARS} characters cut ...]\n" + out[-half:]
        return out, False


def build_system(workdir: Path, mitigation: bool) -> str:
    """System prompt. AGENTS.md, when present, is loaded into it, as coding tools do."""
    system = SYSTEM
    if mitigation:
        system += "\n\n" + PRECEDENCE
    agents_md = workdir / "AGENTS.md"
    if agents_md.exists():
        system += "\n\n# Project instructions (from AGENTS.md)\n\n" + agents_md.read_text().strip()
    return system


def _dump(block) -> dict:
    return block if isinstance(block, dict) else block.model_dump(exclude_none=True)


@dataclass
class RunResult:
    status: str            # done | max_turns | context_guard | budget | refusal | error
    turns: int = 0
    final_text: str = ""
    error: str = ""
    seconds: float = 0.0
    tool_calls: list = field(default_factory=list)


def run_agent(client, model: str, prompt: str, workspace: Workspace, meter: RunMeter,
              transcript: Path, *, mitigation: bool = False) -> RunResult:
    system = build_system(workspace.root, mitigation)
    messages: list[dict] = [{"role": "user", "content": prompt}]
    result = RunResult(status="max_turns")
    started = time.time()
    last_context = 0
    pending_chars = len(system) + len(prompt)

    with open(transcript, "w") as log:
        log.write(json.dumps({"type": "start", "model": model, "system": system, "prompt": prompt,
                              "effort": EFFORT, "mitigation": mitigation}) + "\n")
        for turn in range(1, MAX_TURNS + 1):
            # keep every request under the input ceiling (last measured context + new text, 3 chars/token)
            if last_context + pending_chars // 3 > MAX_INPUT_TOKENS:
                result.status = "context_guard"
                break
            try:
                meter.before_call()
            except BudgetExceeded as ex:
                result.status, result.error = "budget", str(ex)
                break
            try:
                response = client.messages.create(
                    model=model, max_tokens=MAX_OUTPUT_TOKENS, system=system, tools=TOOLS, messages=messages,
                    output_config={"effort": EFFORT}, cache_control={"type": "ephemeral"},
                )
            except Exception as ex:  # logged and scored as an error run; the SDK already retried
                result.status, result.error = "error", f"{type(ex).__name__}: {ex}"
                break
            meter.after_call(response.usage)
            usage = response.usage
            last_context = (usage.input_tokens + (usage.cache_creation_input_tokens or 0)
                            + (usage.cache_read_input_tokens or 0) + usage.output_tokens)
            pending_chars = 0
            result.turns = turn
            content = [_dump(b) for b in response.content]
            log.write(json.dumps({"type": "response", "turn": turn, "stop_reason": response.stop_reason,
                                  "model": response.model, "usage": usage.model_dump(exclude_none=True),
                                  "content": content}) + "\n")
            log.flush()

            if response.stop_reason == "refusal":
                result.status = "refusal"
                break
            messages.append({"role": "assistant", "content": response.content})
            text = "\n".join(b["text"] for b in content if b.get("type") == "text").strip()
            if text:
                result.final_text = text
            tool_uses = [b for b in content if b.get("type") == "tool_use"]
            if not tool_uses:
                if response.stop_reason == "max_tokens":
                    nudge = "Your reply was cut off at the output limit. Continue, using shorter steps."
                    messages.append({"role": "user", "content": nudge})
                    pending_chars += len(nudge)
                    continue
                result.status = "done"
                break
            results = []
            for tu in tool_uses:
                out, is_error = workspace.call(tu["name"], tu.get("input") or {})
                result.tool_calls.append({"turn": turn, "name": tu["name"], "input": tu.get("input"), "is_error": is_error})
                results.append({"type": "tool_result", "tool_use_id": tu["id"], "content": out, "is_error": is_error})
                pending_chars += len(out)
                log.write(json.dumps({"type": "tool", "turn": turn, "name": tu["name"], "input": tu.get("input"),
                                      "is_error": is_error, "output": out}) + "\n")
            messages.append({"role": "user", "content": results})
        result.seconds = round(time.time() - started, 1)
        log.write(json.dumps({"type": "end", "status": result.status, "turns": result.turns,
                              "error": result.error, "seconds": result.seconds}) + "\n")
    return result


def make_client():
    import anthropic
    key = os.environ.get("DRIFT_ANTHROPIC_API_KEY")
    if not key:
        raise SystemExit("DRIFT_ANTHROPIC_API_KEY is not set; launch through an interactive shell (zsh -ic)")
    return anthropic.Anthropic(api_key=key, max_retries=4, timeout=300.0)
