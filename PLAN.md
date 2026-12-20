# AgentHub Phase 1 Implementation Plan

## Objective

Build a portfolio-ready internal enterprise assistant that can answer questions from
fictional company documents, retrieve filtered tasks, retain conversation context, and
show tool execution activity.

## Architecture

The Streamlit client calls a FastAPI API. The API delegates to one central OpenAI Agents
SDK agent. Typed function tools call deterministic local services backed by mock JSON
data. The SDK's `SQLiteSession` stores conversation history, while application-owned
SQLite tables record agent runs and tool lifecycle events through `RunHooks`.

## Deliverables

1. Python 3.12 project configuration, environment template, and project rules.
2. Typed domain models, JSON repositories, search/filter services, and SDK tools.
3. Central agent orchestration with bounded turns, persistent memory, and monitoring.
4. FastAPI endpoints and a Streamlit chat/tool-activity interface.
5. Credential-free unit/API tests, Docker packaging, and portfolio documentation.

## Phase 1 boundaries

Phase 1 intentionally excludes external integrations, semantic/vector retrieval,
multi-agent orchestration, authentication/RBAC, workflow automation, and approval flows.
The package boundaries allow those capabilities to be introduced later without replacing
the current API and domain layers.
