from typing import TypedDict


class AgentState(TypedDict):
    """The state object that gets passed around the LangGraph."""

    code: str  # the function's own source
    context: str  # summaries of the top-level definitions it uses
    language: str
    function_name: str
    start_line: int  # where the function starts in the submitted file
    analysis: dict | None  # The Pydantic output
    error: str | None
    linter_errors: list[str]  # findings inside this function, file line numbers
