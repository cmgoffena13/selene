# Architecture

## Repo Purpose

A local AI CLI / TUI

## High Level Concepts
 - `agent`: logic loop to solve the problem

## High Level Code Components
 - `src/cli`: holds CLI commands and run command

## Performance Guidance

Given LLM calls are slow, high performance is mandatory

## Main Architecture Components

## Main Python Packages
 - `pydantic`: validate data and json files
 - `thoughtflow`: abstracts all AI / LLM work, simplifying workflow
    - ALL workflows should use thoughtflow if able
 - `orjson`: fast json serialization/deserialization

## General Workflow