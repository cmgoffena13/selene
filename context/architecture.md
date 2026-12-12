# Architecture

## Repo Purpose

A local AI CLI / TUI

## High Level Concepts
 - `agent`: logic loop to solve the problem

## High Level Code Components
 - `src/cli`: holds CLI commands and run command
 - `src/cli/chat/`: holds textual TUI code
 - `src/cli/commands/`: holds command logic
 - `src/core/`: internal agentic logic
 - `src/core/agents/`: holds agent code
 - `src/core/tools/`: holds tool code

## Performance Guidance

Given LLM calls are slow, high performance is mandatory

## Main Architecture Components

## Main Python Packages
 - `pydantic`: validate data and json files
 - `thoughtflow`: abstracts all AI / LLM work, simplifying workflow
    - ALL workflows should use thoughtflow if able
 - `orjson`: fast json serialization/deserialization

## General Workflow