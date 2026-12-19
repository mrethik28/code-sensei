import logging

from langchain_core.prompts import ChatPromptTemplate

from llm import get_llm
from schemas import CodeSenseiAnalysis
from shared_state import AgentState

logger = logging.getLogger(__name__)

# Everything that varies is a template variable, so braces in code or
# instructions can never break the template.
PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are a Senior {lang} Engineer and Code Sensei. "
            "Explain code to junior devs and catch 'Knowledge Debt'.\n"
            "SPECIFIC FOCUS: {instructions}\n"
            "CRITICAL RULES:\n"
            "1. Identify Big O complexity issues.\n"
            "2. Suggest specific fixes matching the language idioms.\n"
            "3. Be kind but firm.\n"
            "4. Report line numbers as they appear in the submitted file: "
            "the function starts at line {start_line}."
            "{linter_context}",
        ),
        ("human", "Analyze this {lang} function named '{name}':\n\n{code}"),
    ],
)


def analyze_with_persona(
    state: AgentState,
    lang_label: str,
    specific_instructions: str,
):
    """Shared logic to call Gemini with a specific persona."""
    try:
        llm = get_llm(0)
    except RuntimeError as e:
        return {"error": str(e)}

    chain = PROMPT | llm.with_structured_output(CodeSenseiAnalysis)

    linter_section = ""
    if state["linter_errors"]:
        errors_str = "\n".join(state["linter_errors"])
        linter_section = (
            "\n\n### STATIC ANALYSIS REPORT (Verified Bugs) ###\n"
            f"{errors_str}\n\n"
            "INSTRUCTION: The code has verified compilation/linting errors. "
            "Explain these errors to the user first, then analyze the logic."
        )

    code = state["code"]
    if state["context"]:
        code = f"{state['context']}\n\n### FUNCTION ###\n{code}"

    try:
        result = chain.invoke(
            {
                "lang": lang_label,
                "instructions": specific_instructions,
                "start_line": state["start_line"],
                "linter_context": linter_section,
                "name": state["function_name"],
                "code": code,
            },
        )
    except Exception as e:
        logger.exception("LLM call failed for %s", state["function_name"])
        return {"error": f"LLM Generation Failed: {e!s}"}

    return {"analysis": result.model_dump()}  # type: ignore[union-attr]
