# Contributing to AEGIS

Thank you for helping improve AEGIS. Keep contributions aligned with the product's two non-negotiables: deterministic evidence and simple operation.

## Development

Use Python 3.12+, Node 20+ and Rust stable. Create a virtual environment, install `.[dev]`, run `npm install` in `frontend`, migrate the DB, and start with `python scripts/dev.py`.

## Before a pull request

- Run `python scripts/qa_release.py`.
- Run the frontend TypeScript/Vite build.
- Keep route handlers thin; business logic belongs in services/repositories.
- Add tests for evidence, state, workflow or metric changes.
- Do not commit controlled documents, runtime databases, logs, backups, credentials or generated user evidence.
- Do not weaken the rule that uncertainty preserves trusted state.

## Style

Prefer explicit, boring correctness over clever hidden state. UI changes should use progressive disclosure and minimize user-facing technical jargon.
