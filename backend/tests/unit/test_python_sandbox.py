from app.providers.sandbox.python_runner import PythonSandboxRunner


def test_sandbox_runs_valid_code_and_passes_unit_tests() -> None:
    runner = PythonSandboxRunner(timeout_seconds=3.0)
    code = """
def two_sum(nums, target):
    seen = {}
    for i, n in enumerate(nums):
        if target - n in seen:
            return [seen[target - n], i]
        seen[n] = i
    return []
"""
    tests = """
assert two_sum([2, 7, 11, 15], 9) == [0, 1]
assert two_sum([3, 2, 4], 6) == [1, 2]
print("ALL_PASSED")
"""
    res = runner.run(code=code, unit_tests=tests)
    assert res.passed is True
    assert res.timed_out is False
    assert res.blocked_reason is None
    assert "ALL_PASSED" in res.stdout


def test_sandbox_reports_failed_assertion() -> None:
    runner = PythonSandboxRunner(timeout_seconds=3.0)
    res = runner.run(
        code="def add(a, b):\n    return a - b\n",
        unit_tests="assert add(2, 3) == 5",
    )
    assert res.passed is False
    assert "AssertionError" in res.stderr


def test_sandbox_blocks_dangerous_imports_and_builtins_before_execution() -> None:
    runner = PythonSandboxRunner(timeout_seconds=3.0)
    for bad_code in [
        "import os\nos.system('echo pwn')",
        "import subprocess\n",
        "open('/etc/passwd')",
        "eval('1+1')",
        "__import__('os')",
        "x = ().__class__.__bases__",
    ]:
        res = runner.run(code=bad_code, unit_tests="assert True")
        assert res.passed is False
        assert res.blocked_reason is not None


def test_sandbox_terminates_infinite_loop_on_timeout() -> None:
    runner = PythonSandboxRunner(timeout_seconds=0.8)
    res = runner.run(
        code="def spin():\n    while True:\n        pass\n",
        unit_tests="spin()",
    )
    assert res.passed is False
    assert res.timed_out is True
