"""
Isolated Python Code Execution Sandbox for CareerTwin Coding Task Verification.
Never executes arbitrary student code inside the Flask server process:
1. Performs AST static analysis to reject dangerous imports, file I/O, eval/exec, and dunder escapes.
2. Runs student code in an isolated `python -I` subprocess inside a temporary directory
   with stripped environment variables (zero API keys or secrets) and a strict timeout.
"""

from __future__ import annotations

import ast
import json
import subprocess
import sys
import tempfile
from pathlib import Path


class CodeSandbox:
    """AST-validated, subprocess-isolated Python test runner."""

    TIMEOUT_SECONDS = 3
    MAX_CODE_CHARS = 8000

    FORBIDDEN_NAMES = {
        "open",
        "eval",
        "exec",
        "compile",
        "__import__",
        "globals",
        "locals",
        "vars",
        "dir",
        "getattr",
        "setattr",
        "delattr",
        "input",
        "breakpoint",
        "exit",
        "quit",
    }

    FORBIDDEN_MODULES = {
        "os",
        "sys",
        "subprocess",
        "socket",
        "shutil",
        "pathlib",
        "ctypes",
        "importlib",
        "urllib",
        "requests",
        "http",
        "sqlite3",
        "threading",
        "multiprocessing",
        "pickle",
    }

    @classmethod
    def validate_ast(cls, code: str) -> tuple[bool, str]:
        """Parse code with AST and block unsafe constructs before execution."""
        if not isinstance(code, str) or not code.strip():
            return False, "Submitted Python code cannot be empty."
        if len(code) > cls.MAX_CODE_CHARS:
            return False, f"Code exceeds maximum allowed length ({cls.MAX_CODE_CHARS} chars)."

        try:
            tree = ast.parse(code)
        except SyntaxError as exc:
            return False, f"Python SyntaxError on line {exc.lineno}: {exc.msg}"

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root_mod = alias.name.split(".")[0]
                    if root_mod in cls.FORBIDDEN_MODULES:
                        return False, f"Import '{root_mod}' is not permitted in the coding sandbox."
            elif isinstance(node, ast.ImportFrom):
                root_mod = (node.module or "").split(".")[0]
                if root_mod in cls.FORBIDDEN_MODULES:
                    return False, f"Import from '{root_mod}' is not permitted in the coding sandbox."
            elif isinstance(node, ast.Name) and node.id in cls.FORBIDDEN_NAMES:
                return False, f"Use of '{node.id}' is not permitted in the coding sandbox."
            elif isinstance(node, ast.Attribute) and node.attr.startswith("__"):
                return False, f"Access to dunder attribute '{node.attr}' is not permitted."

        return True, "OK"

    @classmethod
    def run_python_tests(
        cls, code: str, function_name: str, test_cases: list[dict]
    ) -> dict:
        """
        Execute `function_name` against `test_cases` inside an isolated subprocess.
        Each test case has `{"args": [...], "expected": ...}`.
        """
        safe, reason = cls.validate_ast(code)
        if not safe:
            return {
                "executed": False,
                "all_passed": False,
                "passed_count": 0,
                "total_count": len(test_cases),
                "error": reason,
                "cases": [],
            }

        runner_script = """
import json
import sys

SAFE_BUILTINS = {
    "abs": abs,
    "all": all,
    "any": any,
    "bool": bool,
    "dict": dict,
    "enumerate": enumerate,
    "float": float,
    "int": int,
    "isinstance": isinstance,
    "len": len,
    "list": list,
    "max": max,
    "min": min,
    "range": range,
    "round": round,
    "set": set,
    "sorted": sorted,
    "str": str,
    "sum": sum,
    "tuple": tuple,
    "zip": zip,
    "Exception": Exception,
    "KeyError": KeyError,
    "IndexError": IndexError,
    "TypeError": TypeError,
    "ValueError": ValueError,
}

payload = json.loads(sys.stdin.read())
student_code = payload["code"]
func_name = payload["function_name"]
test_cases = payload["test_cases"]

namespace = {"__builtins__": SAFE_BUILTINS}
try:
    exec(compile(student_code, "<student_submission>", "exec"), namespace, namespace)
except Exception as exc:
    print(json.dumps({
        "executed": False,
        "all_passed": False,
        "passed_count": 0,
        "total_count": len(test_cases),
        "error": f"Runtime error while loading code: {type(exc).__name__}: {exc}",
        "cases": [],
    }))
    sys.exit(0)

target_fn = namespace.get(func_name)
if not callable(target_fn):
    print(json.dumps({
        "executed": False,
        "all_passed": False,
        "passed_count": 0,
        "total_count": len(test_cases),
        "error": f"Expected function `{func_name}` was not defined.",
        "cases": [],
    }))
    sys.exit(0)

results = []
passed = 0
for idx, tc in enumerate(test_cases):
    args = tc.get("args", [])
    expected = tc.get("expected")
    try:
        actual = target_fn(*args)
        ok = actual == expected
        if ok:
            passed += 1
        results.append({
            "case": idx + 1,
            "passed": ok,
            "expected": expected,
            "actual": actual,
            "error": None,
        })
    except Exception as exc:
        results.append({
            "case": idx + 1,
            "passed": False,
            "expected": expected,
            "actual": None,
            "error": f"{type(exc).__name__}: {exc}",
        })

print(json.dumps({
    "executed": True,
    "all_passed": passed == len(test_cases) and len(test_cases) > 0,
    "passed_count": passed,
    "total_count": len(test_cases),
    "error": None,
    "cases": results,
}))
"""

        payload = json.dumps(
            {
                "code": code,
                "function_name": function_name,
                "test_cases": test_cases,
            }
        )

        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            script_path = Path(tmpdir) / "runner.py"
            script_path.write_text(runner_script, encoding="utf-8")

            # Strip ALL secrets/environment variables before spawning isolated python -I
            clean_env = {
                "PYTHONNOUSERSITE": "1",
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONIOENCODING": "utf-8",
            }
            if "SYSTEMROOT" in __import__("os").environ:
                clean_env["SYSTEMROOT"] = __import__("os").environ["SYSTEMROOT"]

            try:
                proc = subprocess.run(
                    [sys.executable, "-I", str(script_path)],
                    input=payload,
                    capture_output=True,
                    text=True,
                    timeout=cls.TIMEOUT_SECONDS,
                    cwd=tmpdir,
                    env=clean_env,
                )
            except subprocess.TimeoutExpired:
                return {
                    "executed": False,
                    "all_passed": False,
                    "passed_count": 0,
                    "total_count": len(test_cases),
                    "error": f"Execution timed out after {cls.TIMEOUT_SECONDS} seconds (check for infinite loops).",
                    "cases": [],
                }

        if proc.returncode != 0 or not proc.stdout.strip():
            return {
                "executed": False,
                "all_passed": False,
                "passed_count": 0,
                "total_count": len(test_cases),
                "error": (proc.stderr or "Sandbox execution failed.").strip()[:300],
                "cases": [],
            }

        try:
            return json.loads(proc.stdout.strip())
        except json.JSONDecodeError:
            return {
                "executed": False,
                "all_passed": False,
                "passed_count": 0,
                "total_count": len(test_cases),
                "error": "Sandbox returned malformed output.",
                "cases": [],
            }
