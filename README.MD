# AI Code Review Agent

An agentic AI system that automatically reviews GitHub Pull Requests using local LLMs (**Ollama**) or any **OpenAI-compatible API**, available both as a CLI tool and a drop-in GitHub Action.

## Features

- **Local or Cloud LLMs**: Run privately for free with local Ollama (`qwen2.5:3b` by default) or use any OpenAI-compatible endpoint (`OPENAI_API_KEY`).
- **CLI & Offline Diff Mode**: Review a live GitHub PR (`--repo owner/repo --pr 1`) or a local `.diff` file (`--diff-file changes.diff`).
- **Safe by Default (Dry Run)**: Prints the review in your terminal unless `--post` is explicitly passed.
- **Smart Diff Filtering & Chunking**: Skips binary files (`patch is None`), lockfiles, and minified assets, and automatically chunks large PRs.
- **GitHub Actions Ready**: Includes [.github/workflows/ai-code-review.yml](.github/workflows/ai-code-review.yml) for automated PR reviews.

---

## System Architecture

```mermaid
flowchart TD
A[Developer Opens Pull Request] --> B[GitHub Repository]
B --> C[GitHub API / Local Diff]
C --> D[GitHubService]
D --> E[Filter & Chunk PR Diff]
E --> F[CodeReviewAgent + Prompt Template]
F --> G[Ollama or OpenAI-Compatible LLM]
G --> H[Structured Markdown Review]
H --> I[CLI Output or GitHub PR Comment]
```

---

## Prerequisites

- **Python 3.10+**
- **Git**
- **Ollama** ([ollama.com](https://ollama.com)) for local reviews — **or** an **OpenAI-compatible API key** for cloud/CI reviews

---

## 1. Quick Setup (Linux / macOS / Windows)

### Option A: One-step setup script

**Linux / macOS:**
```bash
git clone https://github.com/tamalbarman/agentic-ai-code-reviewer.git
cd agentic-ai-code-reviewer
chmod +x scripts/setup.sh
./scripts/setup.sh
```

**Windows (Command Prompt):**
```bat
git clone https://github.com/tamalbarman/agentic-ai-code-reviewer.git
cd agentic-ai-code-reviewer
scripts\setup.bat
```

### Option B: Manual setup

```bash
git clone https://github.com/tamalbarman/agentic-ai-code-reviewer.git
cd agentic-ai-code-reviewer
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate.bat
pip install -r requirements.txt
cp .env.example .env            # Windows: copy .env.example .env
```

---

## 2. How to Get Your GitHub Access Token (`GITHUB_TOKEN`)

A GitHub Personal Access Token is required to read Pull Request diffs and post review comments. *(Not needed if you only use `--diff-file` locally.)*

### Fine-grained Token (Recommended)
1. Sign in to GitHub and go to **Settings** (profile menu, top-right) → **Developer settings** (bottom of left sidebar).
2. Open **Personal access tokens → Fine-grained tokens → Generate new token**.
3. Set a token name (e.g. `ai-code-reviewer`) and expiration.
4. Under **Repository access**, choose **All repositories** (or **Only select repositories**).
5. Under **Permissions → Repository permissions**, set:
   - **Contents**: `Read-only`
   - **Pull requests**: `Read and write`
   - **Metadata**: `Read-only` *(auto-selected)*
6. Click **Generate token** and copy it immediately.

### Classic Token (Alternative)
1. Go to **Settings → Developer settings → Personal access tokens → Tokens (classic) → Generate new token (classic)**.
2. Check **`repo`** (or **`public_repo`** for public repositories only).
3. Click **Generate token** and copy it.

### Add the token to `.env`
Open `.env` and set:
```env
GITHUB_TOKEN=github_pat_your_token_here
```
> **Security note:** `.env` is listed in `.gitignore` and will never be committed to Git.

---

## 3. Configure & Start the LLM

### Using Ollama (Local & Free — Default)
1. Start the Ollama server:
   ```bash
   ollama serve
   ```
2. Pull the default model (or any model you prefer):
   ```bash
   ollama pull qwen2.5:3b
   ```
3. Verify your installed models:
   ```bash
   ollama list
   ```
*(To use a different local model, update `OLLAMA_MODEL` in `.env` or pass `--model <name>`.)*

### Using an OpenAI-Compatible API (Cloud / CI)
Set these in `.env`:
```env
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-your-key-here
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4o-mini
```

---

## 4. Usage Examples

Activate your virtual environment first (`source venv/bin/activate` on Linux/macOS, or `venv\Scripts\activate.bat` on Windows):

```bash
# 1. Review local uncommitted changes offline (no GitHub token needed)
git diff > local.diff
python main.py --diff-file local.diff

# 2. Preview a review on a GitHub Pull Request (dry-run, prints to terminal only)
python main.py --repo OWNER/REPO --pr 1

# 3. Review and post the comment directly to the GitHub Pull Request
python main.py --repo OWNER/REPO --pr 1 --post

# 4. Override the provider or model for a single run
python main.py --repo OWNER/REPO --pr 1 --provider ollama --model qwen2.5:3b
python main.py --repo OWNER/REPO --pr 1 --provider openai --model gpt-4o-mini

# 5. Include lockfiles/minified files that are skipped by default
python main.py --repo OWNER/REPO --pr 1 --include-ignored
```

---

## 5. Running Unit Tests

```bash
python3 -m unittest discover -s tests -v
```

---

## 6. Automated PR Reviews with GitHub Actions

This repository includes a reusable composite action ([action.yml](action.yml)), so you can add automated PR reviews to **any** GitHub repository without copying the source code.

1. In your repository, create `.github/workflows/ai-code-review.yml`:
   ```yaml
   name: AI Code Review

   on:
     pull_request:
       types: [opened, synchronize, reopened]

   permissions:
     contents: read
     pull-requests: write

   jobs:
     review:
       runs-on: ubuntu-latest
       steps:
         - name: Run AI Code Review
           uses: tamalbarman/agentic-ai-code-reviewer@main
           with:
             openai-api-key: ${{ secrets.OPENAI_API_KEY }}
             openai-model: gpt-4o-mini
   ```
2. Go to **GitHub Repository → Settings → Secrets and variables → Actions** and add **`OPENAI_API_KEY`** (`GITHUB_TOKEN` is provided automatically).

> **Tip:** To use another OpenAI-compatible provider (e.g. Groq, OpenRouter, or Gemini's OpenAI-compatible endpoint), pass `openai-base-url` and `openai-model` under `with:`. Set `post: "false"` to preview reviews in the workflow logs without commenting on the PR.

---

## Troubleshooting

- **`Could not connect to Ollama at http://localhost:11434/api/generate`**: Run `ollama serve` in a separate terminal before running `main.py`.
- **`GITHUB_TOKEN is not set`**: Ensure `.env` exists in the project root and contains `GITHUB_TOKEN=...`, or export it in your shell.
- **Model not found**: Run `ollama list` to confirm the exact model tag and pass `--model <tag>` or update `OLLAMA_MODEL` in `.env`.
