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

From source: `make compile` → `dist/selene.dist/selene`.

## Usage

Call `selene` to open the TUI

<p align="center">
  <img alt="Selene TUI" src="static/Selene_TUI.svg" width="100%">
</p>

## Commands

| Command | Description |
| --- | --- |
| `config` | Show Selene config info |
| `update` | Replace the installed tree with a release (`--version` optional; default is latest). |
| `ask` | Ask Selene a question. One question, one answer. |
| `index` | Index a directory (local RAG index) |

## Local Setup

1. Install Ollama: `brew install --cask ollama-app`
2. Download your local LLM model & Embedding model through Ollama 
  a. `ollama pull gemma4:12b`
  b. `ollama pull nomic-embed-text`
3. View your config: `selene config`
4. Set config values: `selene config set TAVILY_API_KEY=XXXX`
5. Index your searchable docs: `selene index /Users/username/Documents/obsidian-vault`
  a. Indexes are incrementally updated on the backend automatically