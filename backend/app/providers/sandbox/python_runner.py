import ast
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

_ALLOWED_IMPORTS = frozenset(
    {
        "math",
        "collections",
        "itertools",
        "heapq",
        "bisect",
        "functools",
        "typing",
        "re",
        "json",
        "statistics",
        "dataclasses",
    }
)

_BLOCKED_CALLS = frozenset(
    {
        "eval",
        "exec",
        "compile",
        "open",
        "__import__",
        "input",
        "breakpoint",
        "globals",
        "locals",
        "vars",
        "dir",
        "getattr",
        "setattr",
        "delattr",
    }
)

_BLOCKED_ATTRS = frozenset(
    {
        "__subclasses__",
        "__bases__",
        "__mro__",
        "__globals__",
        "__builtins__",
        "__code__",
        "__class__",
    }
)

_MAX_OUTPUT_CHARS = 64 * 1024


@dataclass(slots=True)
class SandboxResult:
    """Outcome of running student Python code against unit tests."""

    passed: bool
    exit_code: int
    stdout: str
    stderr: str
    timed_out: bool = False
    blocked_reason: str | None = None


class SandboxRunnerProtocol(Protocol):
    """Port for executing student Python submissions safely."""

    def run(self, code: str, unit_tests: str) -> SandboxResult: ...


def _validate_ast(code: str) -> str | None:
    """Inspect student code AST against import and builtin allowlists."""
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return f"SyntaxError at line {exc.lineno}: {exc.msg}"

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root_pkg = alias.name.split(".", 1)[0]
                if root_pkg not in _ALLOWED_IMPORTS:
                    return f"Disallowed import '{alias.name}'."
        elif isinstance(node, ast.ImportFrom):
            root_pkg = (node.module or "").split(".", 1)[0]
            if root_pkg not in _ALLOWED_IMPORTS:
                return f"Disallowed import from '{node.module}'."
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in _BLOCKED_CALLS:
                return f"Disallowed builtin call '{node.func.id}()'."
        elif isinstance(node, ast.Attribute) and node.attr in _BLOCKED_ATTRS:
            return f"Disallowed attribute access '{node.attr}'."

    return None


class PythonSandboxRunner:
    """Executes student Python code + unit tests in an isolated timed subprocess."""

    def __init__(self, timeout_seconds: float = 3.0) -> None:
        self._timeout = timeout_seconds

    def run(self, code: str, unit_tests: str) -> SandboxResult:
        blocked = _validate_ast(code)
        if blocked is not None:
            return SandboxResult(
                passed=False,
                exit_code=-1,
                stdout="",
                stderr=blocked,
                timed_out=False,
                blocked_reason=blocked,
            )

        combined_script = f"{code.rstrip()}\n\n# --- Unit Tests ---\n{unit_tests.lstrip()}\n"
        with tempfile.TemporaryDirectory() as tmp_dir:
            script_path = Path(tmp_dir) / "submission.py"
            script_path.write_text(combined_script, encoding="utf-8")

            try:
                proc = subprocess.run(  # noqa: S603
                    [sys.executable, "-I", str(script_path)],
                    cwd=tmp_dir,
                    capture_output=True,
                    text=True,
                    timeout=self._timeout,
                    shell=False,
                )
            except subprocess.TimeoutExpired as exc:
                stdout = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
                return SandboxResult(
                    passed=False,
                    exit_code=-1,
                    stdout=stdout[:_MAX_OUTPUT_CHARS],
                    stderr=f"Execution timed out after {self._timeout}s.",
                    timed_out=True,
                )

        return SandboxResult(
            passed=proc.returncode == 0,
            exit_code=proc.returncode,
            stdout=proc.stdout[:_MAX_OUTPUT_CHARS],
            stderr=proc.stderr[:_MAX_OUTPUT_CHARS],
            timed_out=False,
        )
