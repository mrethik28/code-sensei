<div align="center">

<img src="client/ninja.svg" alt="" width="88" height="88">

# Code Sensei

**An AI code reviewer that explains your code one function at a time.**<br>
Paste code, and the Sensei breaks it into functions, then explains each one, estimates its complexity, scores it and flags problems with fixes.

![React](https://img.shields.io/badge/React-149ECA?logo=react&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-06B6D4?logo=tailwindcss&logoColor=white)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?logo=langchain&logoColor=white)
![Gemini](https://img.shields.io/badge/Gemini-8E75B2?logo=googlegemini&logoColor=white)

</div>

---

## ✨ Features

| | |
| --- | --- |
| 🧩 **Function by function** | Tree-sitter parses the code into functions, so each gets its own review card, linked to its lines in the editor. |
| 🥷 **Language experts** | A LangGraph agent routes each function to an expert prompt for its language: Python, JavaScript/TypeScript, C/C++, Java or C#, with a generic fallback. |
| 📋 **Structured reviews** | Each review has a plain-English explanation, a Big-O estimate, a 1–10 quality score, and a list of issues with severity, line number and suggested fix. |
| 🔍 **Linter context** | For Python, flake8 checks the whole file first, and each function's review gets the findings in its lines. |
| 💬 **Chat with the Sensei** | Ask follow-up questions about the code you're reviewing. |
| 👍 **Feedback loop** | Upvote or downvote explanations. Votes are stored per code snippet to build a dataset of good and bad explanations. |
| ✍️ **Monaco editor** | The same editor as VS Code, with syntax highlighting for every supported language. |

## 🧠 How a review works

```
code ─► tree-sitter splits it into functions
     ─► linter checks the whole file (Python: flake8)
          │
          ▼  for each function, up to 4 at once
     guardrail ─► route by language
                                               ├─ Python expert
                                               ├─ JS/TS expert
                                               ├─ C/C++ expert
                                               ├─ Java expert
                                               ├─ C# expert
                                               └─ generic expert
                                                      │
                                                      ▼
                                  Gemini returns a structured review
```

## 🧰 How it's built

| Part | Tech |
| --- | --- |
| Client | React 19, Vite, Tailwind CSS 4, Monaco Editor, Framer Motion |
| Server | Python, FastAPI |
| AI | LangGraph + LangChain with Gemini 2.5 Flash; Pydantic schemas for structured output |
| Parsing | tree-sitter grammars for Python, JavaScript, C++, Java and C# |
| Storage | SQLite for feedback |

```
client/              React app, runs on :5173
  src/components/    editor, Sensei panel, chat
server/              FastAPI app, runs on :8000
  ai_agent.py        the LangGraph review pipeline
  llm.py             shared Gemini client
  experts/           language-specific expert prompts
  parser_engine.py   tree-sitter function extraction
  chat_agent.py      follow-up chat
  tests/             pytest suite (no API key needed)
```

## 🛠️ Run it locally

You need Python 3.10+, Node.js, and a Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey).

**1. Server**
```sh
cd server
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
echo "GOOGLE_API_KEY=your-key-here" > .env
fastapi dev backend.py     # http://localhost:8000
```

**2. Client** (in a second terminal)
```sh
cd client
npm install
npm run dev                # http://localhost:5173
```

### Configuration

| Variable | Where | Default |
| --- | --- | --- |
| `GOOGLE_API_KEY` | `server/.env` | required |
| `GEMINI_MODEL` | `server/.env` | `gemini-2.5-flash` |
| `CORS_ORIGINS` | `server/.env` | `http://localhost:5173,http://localhost:3000` |
| `MAX_CONCURRENT_REVIEWS` | `server/.env` | `4` |
| `MAX_FUNCTIONS_PER_REQUEST` | `server/.env` | `30` |
| `CODE_SENSEI_DB` | `server/.env` | `server/training_data.db` |
| `VITE_API_URL` | `client/.env` | `http://localhost:8000` |

### Tests

```sh
cd server && pip install -r requirements-dev.txt && python -m pytest tests
cd client && npm run lint && npm run build
```

CI runs both on every push and pull request.

## 📜 History

This repo combines the original `code-sensei-client` and `code-sensei-server` repositories, with their full commit history.
