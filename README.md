# AgentOS 多智能体工作台

> Multi-agent workbench for software engineering knowledge tasks: code review, documentation generation, and dependency audit.

## Overview

AgentOS is a multi-agent workbench where you submit a public Git repository URL and three specialized AI agents autonomously analyze it in parallel:

- **CodeReviewAgent**: Identifies code smells, security risks, and improvement opportunities
- **DocumentationAgent**: Generates README, API docs, and architecture documentation
- **DependencyAgent**: Checks dependencies for vulnerabilities and outdated versions

Each agent runs a hand-coded ReAct (Reason-Act-Observe) loop, autonomously calling tools to explore the codebase.

## Installation

### Prerequisites
- Docker 20+ (recommended) or Python 3.12 + Node.js 20

### Docker (Recommended)
```bash
docker build -t agentos .
docker run -p 8000:8000 -v agentos_data:/app/data agentos
```

### Local Development
```bash
pip install -r requirements.txt
cd frontend && npm install && npm run build && cd ..
make run
```

## Running

1. Open `http://localhost:8000` in your browser
2. Configure your OpenAI API key (see Security below)
3. Enter a public Git repository URL
4. Select agents (or use all three)
5. Click "Start Analysis"
6. View real-time progress and final reports

## Security

### API Key Configuration

AgentOS uses dual storage for your OpenAI API key:
- **Primary**: OS keyring (Windows Credential Manager)
- **Fallback**: `.env` file (plaintext, file permission 600)

**Never** use `export OPENAI_API_KEY=...` in your shell — it enters shell history.

**Docker**: Set key via environment variable or WebUI credential manager:
```bash
docker run -p 8000:8000 -e OPENAI_API_KEY=sk-... -v agentos_data:/app/data agentos
```

**Key management commands** (via WebUI or API):
- Setup: `POST /api/credentials/setup` with `{"api_key": "sk-..."}`
- Status: `GET /api/credentials/status` (shows `configured (sk-****1234)`, never plaintext)
- Clear: Remove via WebUI

### Security Boundaries
- API key is never hardcoded in source code
- API key is never committed to Git (`.env` in `.gitignore`)
- API key is never logged in plaintext (structlog mask filter)
- Agent tool calls are sandboxed to the cloned repo directory (path traversal blocked by Guardrails)
- Agent iterations are capped (MAX_ITERATIONS=10) to prevent infinite loops

## Distribution

### Docker Image
```bash
docker build -t agentos .
docker run -p 8000:8000 -v agentos_data:/app/data agentos
```

### Public Deployment
Deployed on Render: [https://agentos.onrender.com](https://agentos.onrender.com)

Set `OPENAI_API_KEY` as an environment variable in Render Dashboard.

### Known Limitations
- Public Git repositories only (no private repos without additional credentials)
- Render free tier sleeps after 15 min inactivity (cold start ~30s)
- Max repo size: 50MB
- Max files analyzed: 500 (larger repos are sampled)

## Directory Structure
```
agentos/           # Python backend
  core/            # Agent kernel (BaseAgent, Orchestrator, ToolRegistry, Guardrails)
  agents/          # Three agents
  tools/           # File, package, web tools
  credentials/     # CredentialManager
  storage/         # SQLite persistence
  api/             # FastAPI app
tests/             # pytest test suite
frontend/          # React + TypeScript WebUI
Dockerfile         # Multi-stage container build
.gitlab-ci.yml     # CI pipeline (unit-test + build)
```

## Development
```bash
make test       # Run tests
make test-cov   # Run tests with coverage (≥80% required)
make run        # Start dev server
```

## License
MIT
