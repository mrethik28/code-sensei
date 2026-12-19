from typing import Literal

from langgraph.graph import END, StateGraph

from experts import (
    cpp_expert,
    csharp_expert,
    generic_expert,
    java_expert,
    js_expert,
    python_expert,
)
from parser_engine import normalize_language
from shared_state import AgentState

MIN_CODE_LENGTH = 5

EXPERTS = {
    "python_expert": python_expert,
    "cpp_expert": cpp_expert,
    "js_expert": js_expert,
    "java_expert": java_expert,
    "csharp_expert": csharp_expert,
    "generic_expert": generic_expert,
}

# Canonical language key (see parser_engine.LANGUAGE_ALIASES) -> expert node.
EXPERT_FOR_LANGUAGE = {
    "python": "python_expert",
    "cpp": "cpp_expert",
    "javascript": "js_expert",
    "typescript": "js_expert",
    "java": "java_expert",
    "csharp": "csharp_expert",
}


def guardrail_node(state: AgentState):
    """Cheap check before routing to the LLM experts."""
    code = state["code"]
    if not code or len(code.strip()) < MIN_CODE_LENGTH:
        return {"error": "Input is too short or empty."}
    return {"error": None}


def route_language(
    state: AgentState,
) -> Literal[
    "python_expert",
    "cpp_expert",
    "js_expert",
    "java_expert",
    "csharp_expert",
    "generic_expert",
    "end",
]:
    if state.get("error"):
        return "end"
    language = normalize_language(state["language"])
    return EXPERT_FOR_LANGUAGE.get(language or "", "generic_expert")  # type: ignore[return-value]


workflow = StateGraph(AgentState)
workflow.add_node("guardrail", guardrail_node)
for name, expert in EXPERTS.items():
    workflow.add_node(name, expert)
    workflow.add_edge(name, END)

workflow.set_entry_point("guardrail")
workflow.add_conditional_edges(
    "guardrail",
    route_language,
    {**{name: name for name in EXPERTS}, "end": END},
)

graph = workflow.compile()


def run_agent(  # noqa: PLR0913
    code: str,
    language: str,
    function_name: str,
    *,
    context: str = "",
    start_line: int = 1,
    linter_errors: list[str] | None = None,
) -> dict:
    initial_state: AgentState = {
        "code": code,
        "context": context,
        "language": language,
        "function_name": function_name,
        "start_line": start_line,
        "analysis": None,
        "error": None,
        "linter_errors": linter_errors or [],
    }

    result = graph.invoke(initial_state)

    if result.get("error"):
        raise ValueError(result["error"])

    return result["analysis"]
