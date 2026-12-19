from typing import Any

import tree_sitter_c_sharp as tree_sitter_csharp
import tree_sitter_cpp
import tree_sitter_java
import tree_sitter_javascript
import tree_sitter_python
from tree_sitter import Language, Node, Parser

# Every spelling of a language the client or an API caller may send, mapped to
# one canonical key. The parser and the expert router both use these keys.
LANGUAGE_ALIASES = {
    "python": "python",
    "py": "python",
    "javascript": "javascript",
    "js": "javascript",
    "typescript": "typescript",
    "ts": "typescript",
    "cpp": "cpp",
    "c++": "cpp",
    "c": "cpp",
    "java": "java",
    "csharp": "csharp",
    "c#": "csharp",
    "cs": "csharp",
}

# Share of ERROR nodes above which the code is assumed to be another language.
MAX_SYNTAX_ERROR_RATE = 0.05

# JS function expressions are only reviewed when bound to a name
# (`const f = () => ...`); inline callbacks stay part of their enclosing function.
JS_EXPRESSION_TYPES = {"arrow_function", "function_expression", "function"}


def normalize_language(lang_name: str) -> str | None:
    """Return the canonical key for a language name, or None if it is unknown."""
    return LANGUAGE_ALIASES.get(lang_name.strip().lower())


class LanguageStrategy:
    def __init__(self, lang_module, function_node_types):
        self.language = Language(lang_module.language())
        self.function_node_types = set(function_node_types)


STRATEGIES = {
    "python": LanguageStrategy(tree_sitter_python, ["function_definition"]),
    "javascript": LanguageStrategy(
        tree_sitter_javascript,
        ["function_declaration", "method_definition", *JS_EXPRESSION_TYPES],
    ),
    "cpp": LanguageStrategy(tree_sitter_cpp, ["function_definition"]),
    "java": LanguageStrategy(
        tree_sitter_java,
        ["method_declaration", "constructor_declaration"],
    ),
    "csharp": LanguageStrategy(
        tree_sitter_csharp,
        ["method_declaration", "local_function_statement"],
    ),
}


class UnsupportedSyntaxError(ValueError):
    """The code does not parse as the language it was submitted as."""


class TreeSitterParser:
    def __init__(self):
        self.parser = Parser()

    def extract_functions(self, code: str, lang_name: str = "python"):
        """
        Split code into functions.

        Returns an empty list when the language has no grammar here, so the
        caller can review the code as one block.
        """
        strategy = STRATEGIES.get(normalize_language(lang_name) or "")
        if not strategy:
            return []

        self.parser.language = strategy.language
        tree = self.parser.parse(code.encode("utf8"))
        root_node = tree.root_node

        self._check_syntax_validity(root_node, lang_name)

        global_symbols = self._build_global_symbol_table(root_node)
        lines = code.split("\n")

        functions: list[dict[str, Any]] = [
            self._process_node(node, lines, global_symbols)
            for node in self._walk(root_node)
            if node.type in strategy.function_node_types
            and self._is_reviewable(node)
        ]
        return functions

    @staticmethod
    def _walk(node: Node):
        """Yield every node of the subtree in document order."""
        stack = [node]
        while stack:
            current = stack.pop()
            yield current
            stack.extend(reversed(current.children))

    def _is_reviewable(self, node: Node) -> bool:
        if node.type in JS_EXPRESSION_TYPES:
            return node.parent is not None and node.parent.type == "variable_declarator"
        return True

    def _build_global_symbol_table(self, root_node: Node):
        """Map the names of top-level definitions (classes, globals, imports) to their nodes."""
        symbols = {}
        for child in root_node.children:
            name = self._get_name(child)
            if name:
                symbols[name] = child
        return symbols

    def _process_node(self, node: Node, lines: list[str], global_symbols: dict):
        start_line = node.start_point[0] + 1
        end_line = node.end_point[0] + 1
        # Reviewed JS expressions are reported with their declaration line.
        if node.type in JS_EXPRESSION_TYPES and node.parent and node.parent.parent:
            start_line = node.parent.parent.start_point[0] + 1

        return {
            "name": self._get_name(node) or "anonymous",
            "start_line": start_line,
            "end_line": end_line,
            "code": "\n".join(lines[start_line - 1 : end_line]),
            "context": self._extract_dependencies(node, lines, global_symbols),
        }

    def _extract_dependencies(self, function_node: Node, lines, global_symbols):
        """Summarize the top-level definitions this function refers to."""
        function_name = self._get_name(function_node)
        used_identifiers = {
            n.text.decode("utf8")
            for n in self._walk(function_node)
            if n.type in {"identifier", "type_identifier"} and n.text
        }
        used_identifiers.discard(function_name)

        context_snippets = [
            self._create_skeleton(global_symbols[identifier], lines)
            for identifier in sorted(used_identifiers)
            if identifier in global_symbols
            and global_symbols[identifier] is not function_node
        ]
        if not context_snippets:
            return ""

        return (
            "### CONTEXT (Dependencies detected via Static Analysis) ###\n"
            + "\n".join(context_snippets)
        )

    def _create_skeleton(self, node: Node, lines: list[str]):
        """Return a token-efficient summary, e.g. 'class User { ... }'."""
        header = lines[node.start_point[0]].strip()
        if node.start_point[0] == node.end_point[0]:
            return header
        if header.endswith("{"):
            return f"{header} ... }}"
        return f"{header} ..."

    def _get_name(self, node: Node) -> str | None:
        # JS: `const f = () => ...` takes its name from the declarator.
        if node.type in JS_EXPRESSION_TYPES:
            parent = node.parent
            if parent is not None and parent.type == "variable_declarator":
                node = parent

        name_node = node.child_by_field_name("name")
        if name_node is None:
            name_node = self._find_declarator_name(node)
        if name_node is None or not name_node.text:
            return None
        return name_node.text.decode("utf8")

    @staticmethod
    def _find_declarator_name(node: Node) -> Node | None:
        """C/C++: dig through pointer/reference declarators to the function's name."""
        declarator = node.child_by_field_name("declarator")
        if declarator is None:
            return None
        for candidate in TreeSitterParser._walk(declarator):
            if candidate.type == "function_declarator":
                return candidate.child_by_field_name("declarator")
        # Not a function (e.g. `int x = 5;`): follow declarators down to the name.
        while (inner := declarator.child_by_field_name("declarator")) is not None:
            declarator = inner
        return declarator

    def _check_syntax_validity(self, root_node: Node, lang_name: str):
        total_nodes = 0
        error_nodes = 0
        for node in self._walk(root_node):
            total_nodes += 1
            if node.type == "ERROR":
                error_nodes += 1
        if total_nodes and error_nodes / total_nodes > MAX_SYNTAX_ERROR_RATE:
            msg = f"High syntax error rate. Are you sure this is {lang_name}?"
            raise UnsupportedSyntaxError(msg)


def get_parser():
    """
    Create a new parser instance for each request.

    This prevents race conditions where Request A changes the language
    while Request B is parsing.
    """
    return TreeSitterParser()
