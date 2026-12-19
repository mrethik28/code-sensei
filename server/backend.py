import asyncio
import hashlib
import logging
import os
import re
from contextlib import asynccontextmanager
from sqlite3 import Connection, DatabaseError
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware

import chat_agent
from ai_agent import run_agent
from database import create_table, get_db
from linter_engine import findings_in_range, lint_file
from parser_engine import (
    TreeSitterParser,
    UnsupportedSyntaxError,
    get_parser,
    normalize_language,
)
from schemas import ChatRequest, CodeRequest, FeedbackRequest

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger("code_sensei")

# Each function is one LLM call: cap how many run at once and per request.
MAX_CONCURRENT_REVIEWS = int(os.getenv("MAX_CONCURRENT_REVIEWS", "4"))
MAX_FUNCTIONS_PER_REQUEST = int(os.getenv("MAX_FUNCTIONS_PER_REQUEST", "30"))

CORS_ORIGINS = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:5173,http://localhost:3000",
).split(",")


@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: ARG001
    create_table()
    yield


app = FastAPI(title="Code Sensei API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in CORS_ORIGINS if origin.strip()],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


async def review_function(
    func: dict,
    language: str,
    lint_messages: list[str],
    semaphore: asyncio.Semaphore,
) -> dict:
    meta = {
        "function_name": func["name"],
        "start_line": func["start_line"],
        "end_line": func["end_line"],
        "code": func["code"],
    }
    async with semaphore:
        logger.info("Analyzing function %s (%s)", func["name"], language)
        try:
            analysis = await run_in_threadpool(
                run_agent,
                func["code"],
                language,
                func["name"],
                context=func.get("context", ""),
                start_line=func["start_line"],
                linter_errors=lint_messages,
            )
        except Exception as e:
            logger.exception("AI analysis failed for %s", func["name"])
            return {"meta": meta, "error": {"message": str(e)}}
    return {"meta": meta, "analysis": analysis}


@app.post("/analyze")
async def analyze_code(
    request: CodeRequest,
    parser: Annotated[TreeSitterParser, Depends(get_parser)],
):
    """Split the code into functions and review each one."""
    raw_code = request.code
    if not raw_code.strip():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Code cannot be empty")

    try:
        functions = await run_in_threadpool(
            parser.extract_functions, raw_code, request.language
        )
    except UnsupportedSyntaxError as e:
        raise HTTPException(422, str(e)) from e

    if not functions:
        functions = [
            {
                "name": "Main Script",
                "code": raw_code,
                "context": "",
                "start_line": 1,
                "end_line": len(raw_code.splitlines()),
            },
        ]

    if len(functions) > MAX_FUNCTIONS_PER_REQUEST:
        raise HTTPException(
            422,
            f"Found {len(functions)} functions; the limit is "
            f"{MAX_FUNCTIONS_PER_REQUEST} per request. Submit a smaller file.",
        )

    findings = await run_in_threadpool(
        lint_file, raw_code, normalize_language(request.language)
    )

    semaphore = asyncio.Semaphore(MAX_CONCURRENT_REVIEWS)
    results = await asyncio.gather(
        *(
            review_function(
                func,
                request.language,
                findings_in_range(findings, func["start_line"], func["end_line"]),
                semaphore,
            )
            for func in functions
        ),
    )
    return {"results": results}


@app.get("/")
def health_check():
    return {
        "status": "active",
        "parser": "tree-sitter-polyglot",
        "agent": "langgraph-multi-expert",
        "version": "v1.1.0",
    }


@app.post("/feedback")
def collect_feedback(
    feedback: FeedbackRequest,
    conn: Annotated[Connection, Depends(get_db)],
):
    normalized_code = re.sub(r"\s+", "", feedback.code)
    code_hash = hashlib.sha256(normalized_code.encode("utf-8")).hexdigest()
    # Column name comes from this fixed mapping, never from user input.
    vote_col = {1: "upvotes", -1: "downvotes"}[feedback.rating]

    query = f"""
        INSERT INTO feedback_loops
        (code_hash, function_name, code_snippet, ai_explanation, {vote_col})
        VALUES (?, ?, ?, ?, 1)
        ON CONFLICT(code_hash, ai_explanation)
        DO UPDATE SET
            {vote_col} = {vote_col} + 1,
            last_updated = CURRENT_TIMESTAMP
    """  # noqa: S608
    try:
        conn.execute(
            query,
            (code_hash, feedback.function_name, feedback.code, feedback.explanation),
        )
        conn.commit()
    except DatabaseError as e:
        logger.exception("Failed to save feedback")
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR, "Failed to save feedback"
        ) from e
    return {"status": "success", "message": "Signal aggregated successfully"}


@app.post("/chat")
def chat_with_sensei(request: ChatRequest):
    try:
        response_text = chat_agent.chat(
            user_message=request.message,
            code_context=request.code_context,
            language=request.language,
            history=request.history,
        )
    except Exception as e:
        logger.exception("Chat failed")
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, "The Sensei could not answer. Try again."
        ) from e
    return {"response": response_text}
