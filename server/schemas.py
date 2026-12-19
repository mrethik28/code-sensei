from typing import Literal

from pydantic import BaseModel, Field, field_validator

# Bounds on request size: every function becomes one LLM call.
MAX_CODE_CHARS = 50_000
MAX_CHAT_MESSAGE_CHARS = 4_000
MAX_CHAT_HISTORY = 40


class CodeRequest(BaseModel):
    code: str = Field(..., max_length=MAX_CODE_CHARS)
    language: str = Field("python", max_length=32)


class FeedbackRequest(BaseModel):
    function_name: str = Field(..., max_length=256)
    code: str = Field(..., max_length=MAX_CODE_CHARS)
    explanation: str = Field(..., max_length=MAX_CODE_CHARS)
    rating: Literal[1, -1]


class CodeIssue(BaseModel):
    issue_type: str = Field(
        ...,
        description="Category of the issue, e.g., 'Time Complexity', 'Security', 'Redundant Logic', 'Naming Convention'",
    )
    severity: str = Field(..., description="Critical, High, Medium, or Low")
    line_number: int = Field(
        ...,
        description="The specific line number where the issue is found (approximate)",
    )
    description: str = Field(
        ...,
        description="A concise explanation of why this is bad logic",
    )
    fix_suggestion: str = Field(
        ...,
        description="A short snippet showing how to fix it (if applicable)",
    )


class CodeSenseiAnalysis(BaseModel):
    complexity_estimate: str = Field(
        ...,
        description="The Big O time complexity (e.g., O(n), O(n^2))",
    )
    plain_english_explanation: str = Field(
        ...,
        description="A simple summary of what this code block does, for a Junior Dev.",
    )
    issues: list[CodeIssue] = Field(
        default_factory=list,
        description="A list of specific bad practices found in the code.",
    )
    quality_score: int = Field(
        ...,
        description="A generic score from 1-10 (10 being perfect code)",
    )

    @field_validator("quality_score")
    @classmethod
    def clamp_score(cls, value: int) -> int:
        # Clamp instead of rejecting, so one out-of-range score doesn't lose the review.
        return max(1, min(10, value))


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., max_length=MAX_CODE_CHARS)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=MAX_CHAT_MESSAGE_CHARS)
    code_context: str = Field(..., max_length=MAX_CODE_CHARS)
    language: str = Field(..., max_length=32)
    history: list[ChatMessage] = Field(default_factory=list, max_length=MAX_CHAT_HISTORY)
