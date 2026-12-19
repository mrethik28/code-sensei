from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

from llm import get_llm
from schemas import ChatMessage

# Slightly creative for conversation.
CHAT_TEMPERATURE = 0.4

PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are a Senior {language} Expert. "
            "The user is asking about the code block below.\n"
            "GUIDELINES:\n"
            "1. Be extremely concise. No fluff. No 'That's a great question'.\n"
            "2. If the user asks for a fix, provide JUST the code snippet and a 1-sentence explanation.\n"
            "3. Use Markdown formatting (``` code blocks) for all code.\n"
            "4. Assume the user is a developer; do not over-explain basic concepts.\n\n"
            "### CONTEXT CODE ###\n{code_context}",
        ),
        MessagesPlaceholder(variable_name="history"),
        ("human", "{input}"),
    ],
)


def chat(
    user_message: str,
    code_context: str,
    language: str,
    history: list[ChatMessage],
) -> str:
    """Answer one conversational turn about a piece of code."""
    lc_history: list[BaseMessage] = [
        HumanMessage(content=msg.content)
        if msg.role == "user"
        else AIMessage(content=msg.content)
        for msg in history
    ]

    chain = PROMPT | get_llm(CHAT_TEMPERATURE)
    response = chain.invoke(
        {
            "language": language,
            "code_context": code_context,
            "history": lc_history,
            "input": user_message,
        },
    )
    return str(response.text)
