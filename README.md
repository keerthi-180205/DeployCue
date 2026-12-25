![DeployCue](./assets/banner.svg)

**DeployCue** is an AI agent that plans AWS deployments, provisions cloud services, runs deployment commands, and diagnoses and fixes failures automatically — with humans approving deployment decisions.

## Core Principle

The LLM can only **propose** an action. Deterministic code **decides** whether it runs. Risk tiers, limits, and human approvals are enforced in code, never in the prompt.

## Status

Currently finishing **Phase 0 (Foundations)**, about to start **Phase 1 (Agent core)**. See the [roadmap](./docs/roadmap.md).

- [x] **Phase 0:** Mapped manual AWS deployment workflow, 4-tier risk model, Deployer vs. Runtime IAM identity split, command research, stack decisions, and project scaffolding (`src/` layout, pytest, ruff)
- [ ] **Phase 1:** Agent loop and typed AWS/Docker tools
- [ ] **Phase 2+:** Safety layer, end-to-end MVP, then the SaaS platform

## Documentation

- [Roadmap](./docs/roadmap.md) — phased plan from MVP to launched SaaS
- [Design Document](./docs/design.md) — workflow, risk tiers, IAM identities, command research, tool-design decisions, stack decisions, and checkpoint log

## License

Apache License 2.0 — see [LICENSE](./LICENSE).
