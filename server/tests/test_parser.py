import pytest

from parser_engine import TreeSitterParser, UnsupportedSyntaxError, normalize_language


@pytest.fixture
def parser():
    return TreeSitterParser()


def names(functions):
    return [f["name"] for f in functions]


@pytest.mark.parametrize(
    ("alias", "expected"),
    [("c++", "cpp"), ("C#", "csharp"), ("JS", "javascript"), ("py", "python"), ("rust", None)],
)
def test_normalize_language(alias, expected):
    assert normalize_language(alias) == expected


def test_cpp_names_exclude_parameters(parser):
    code = (
        "int add(int a, int b) { return a + b; }\n"
        "std::string Foo::bar() const { return s; }\n"
        "int* make() { return nullptr; }\n"
        "int& ref() { return x; }\n"
    )
    assert names(parser.extract_functions(code, "cpp")) == ["add", "Foo::bar", "make", "ref"]


def test_cpp_alias_parses_as_cpp(parser):
    assert names(parser.extract_functions("int f() { return 1; }", "c++")) == ["f"]


def test_js_skips_inline_callbacks_and_names_bound_arrows(parser):
    code = (
        "const double = (xs) => xs.map((y) => y * 2);\n"
        "function keep() { return [1].filter((z) => z); }\n"
    )
    functions = parser.extract_functions(code, "javascript")
    assert names(functions) == ["double", "keep"]
    assert functions[0]["start_line"] == 1


def test_unsupported_language_returns_no_functions(parser):
    assert parser.extract_functions("fn main() {}", "rust") == []


def test_wrong_language_is_rejected(parser):
    with pytest.raises(UnsupportedSyntaxError):
        parser.extract_functions("def f(:\n  ]]]\n", "java")


def test_function_code_is_separate_from_context(parser):
    code = "import os\nclass User:\n    pass\n\ndef load(path):\n    u = User()\n    return os.path.join(path)\n"
    [func] = parser.extract_functions(code, "python")
    assert func["code"].startswith("def load(path):")
    assert "class User: ..." in func["context"]
    assert "import os" in func["context"]
    assert (func["start_line"], func["end_line"]) == (5, 7)
