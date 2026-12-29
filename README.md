<p align="center">
  <img alt="Selene" src="static/logo.svg" width="560">
</p>

> <p align="center"><em>"Like the weapons of the previous century, we too would become obsolete. Pity, because I lived for it"</em></p>

<p align="center">
  <img alt="Lines of Code" src="https://aschey.tech/tokei/github/cmgoffena13/selene?category=code">
  <a href="https://github.com/cmgoffena13/selene/actions"><img alt="Build Status" src="https://github.com/cmgoffena13/selene/actions/workflows/build-release.yml/badge.svg"></a>
  <img alt="License" src="https://img.shields.io/badge/license-MIT-informational?style=flat">
</p>

## Install

macOS / Linux:

```bash
curl -fsSL https://raw.githubusercontent.com/cmgoffena13/selene/main/install.sh | sh
```

Windows (PowerShell):

```powershell
irm https://raw.githubusercontent.com/cmgoffena13/selene/main/install.ps1 | iex
```

Installs the standalone tree to `~/.local/share/selene` and links `~/.local/bin/selene` on macOS/Linux, or installs to `%LOCALAPPDATA%\selene\selene.exe` on Windows. 

From source: `make compile` → `dist/selene.dist/selene`

## Local Setup

1. Install Selene
2. Install Ollama
3. Download your local LLM model & embedding model through Ollama: `ollama pull MODEL-NAME`
4. View & set Selene config values: `selene config` & `selene config set KEY=VALUE`

## Usage

Call `selene` to open the TUI

<p align="center">
  <img alt="Selene TUI" src="static/Selene_TUI.svg" width="100%">
</p>

## Core Components
 - [Ollama](https://github.com/ollama/ollama): manage and serve local LLM & embedding models
 - [Thoughtflow](https://github.com/jrolf/thoughtflow): orchestrate agent memory and logic
 - [LEANN](https://github.com/StarTrail-org/LEANN): create, maintain, and search local vector indexes
 - [Tavily](https://www.tavily.com/): AI web search
 - [Textual](https://github.com/Textualize/textual): intuitive TUI  

## Tools

| Tool | Description |
| --- | --- |
| `web_search` | Search the live web (requires `TAVILY_API_KEY`) |
| `knowledge_search` | Search local vector indexes (requires `OLLAMA_EMBEDDING_MODEL`) |
| `file_content_search` | Search local files under the current directory (requires the `rg` binary) |
| `read_file` | Read a local text file under the current directory (requires the `file_content_search` tool) |
| `query_file` | Query local tabular files with SQL (requires the `duckdb` binary) |

## Commands

| Command | Description |
| --- | --- |
| `config` | Show Selene config info (`set` and `unset` values) |
| `update` | Replace the installed tree with a release (`--version` optional; default is latest) |
| `ask` | Ask Selene a question: one question, one answer, no history |
| `index` | Build a vector index from a directory (index is automatically maintained after creation) |

## Config Values

| Key | Description |
| --- | --- |
| `OLLAMA_MODEL` | Local chat model used by Selene (required) |
| `OLLAMA_HOST` | Ollama server URL (required) |
| `OLLAMA_MODEL_REASONING_EFFORT` | Model reasoning effort: `low`, `medium`, `high`, or `none` (optional) |
| `OLLAMA_EMBEDDING_MODEL` | Embedding model for local vector indexes (optional) |
| `TAVILY_API_KEY` | API key for web search (optional) |
| `GLOBAL_USER_CONTEXT` | Context injected into every chat prompt (optional) |
| `TOOL_WEB_SEARCH_DISABLE` | Disable web search when that tool is available |
| `TOOL_KNOWLEDGE_SEARCH_DISABLE` | Disable knowledge search when that tool is available |
| `TOOL_FILE_CONTENT_SEARCH_DISABLE` | Disable file content search when that tool is available |
| `TOOL_READ_FILE_DISABLE` | Disable read file when that tool is available |
| `TOOL_QUERY_FILE_DISABLE` | Disable query file when that tool is available |