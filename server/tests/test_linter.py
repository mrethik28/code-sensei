from linter_engine import findings_in_range, lint_file

CODE = """import os


def uses_import(path):
    return os.path.join(path, "x")


def broken():
    return undefined_name
"""


def test_imports_used_in_functions_are_not_flagged():
    findings = lint_file(CODE, "python")
    assert findings_in_range(findings, 4, 5) == []


def test_undefined_name_reported_with_file_line():
    findings = lint_file(CODE, "python")
    [message] = findings_in_range(findings, 8, 9)
    assert message.startswith("Line 9")
    assert "F821" in message


def test_other_languages_are_not_linted():
    assert lint_file("int main() {}", "cpp") == []
