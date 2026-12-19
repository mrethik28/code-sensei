import logging
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)

LINT_TIMEOUT_SECONDS = 20
# path:line:col: CODE message
FLAKE8_LINE = re.compile(r"^.*?:(\d+):(\d+): (.*)$")


@dataclass(frozen=True)
class LintFinding:
    line: int
    column: int
    message: str

    def __str__(self) -> str:
        return f"Line {self.line}, col {self.column}: {self.message}"


def run_python_linter(code: str) -> list[LintFinding]:
    """
    Run flake8 over a whole Python file.

    Lint the full file, not single functions: a function on its own would
    report every import and module-level name it uses as undefined.
    Only syntax errors and undefined names are selected (E9, F63, F7, F82).
    """
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".py", delete=False, encoding="utf-8"
    ) as temp:
        temp.write(code)
        temp_path = temp.name

    try:
        result = subprocess.run(  # noqa: S603
            [
                sys.executable,
                "-m",
                "flake8",
                temp_path,
                "--select=E9,F63,F7,F82",
                "--format=default",
            ],
            check=False,
            capture_output=True,
            text=True,
            timeout=LINT_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.TimeoutExpired):
        logger.exception("flake8 failed to run")
        return []
    finally:
        Path(temp_path).unlink(missing_ok=True)

    findings = []
    for line in result.stdout.splitlines():
        match = FLAKE8_LINE.match(line)
        if match:
            findings.append(
                LintFinding(int(match[1]), int(match[2]), match[3].strip()),
            )
    return findings


def lint_file(code: str, language: str | None) -> list[LintFinding]:
    """Lint a whole file in a supported language. Other languages return no findings."""
    if language == "python":
        return run_python_linter(code)
    return []


def findings_in_range(
    findings: list[LintFinding], start_line: int, end_line: int
) -> list[str]:
    return [str(f) for f in findings if start_line <= f.line <= end_line]
