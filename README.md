<p align="center">
  <img alt="Selene" src="static/logo.svg" width="560">
</p>

<p align="center">
  <img alt="Lines of Code" src="https://aschey.tech/tokei/github/cmgoffena13/selene?category=code">
  <a href="https://github.com/cmgoffena13/selene/actions"><img alt="Build Status" src="https://github.com/cmgoffena13/selene/actions/workflows/build-release.yml/badge.svg"></a>
  <img alt="License" src="https://img.shields.io/badge/license-MIT-informational?style=flat">
</p>

> *"Like the weapons of the previous century, we too would become obsolete. Pity, because I lived for it"*

Selene is a local command-line AI powered by [Ollama](https://ollama.com) & [Thoughtflow](https://github.com/jrolf/thoughtflow/tree/main)

## Install

macOS / Linux:

```bash
make install
```

Windows (PowerShell):

```powershell
make install
```

Installs project dependencies and copies `.env.example` to `.env` when `.env` is missing. From source: `make compile` → `dist/selene`.

Run `./selene` in the project directory to show the help screen.

> Note: Fill in the `.env` file after install.
