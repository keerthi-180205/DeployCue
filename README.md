![DeployCue](./assets/banner.svg)

**DeployCue** is an AI agent that plans AWS deployments, provisions cloud services, runs deployment commands, and diagnoses and fixes failures automatically — with humans approving deployment decisions.

## Core Principle

The LLM can only **propose** an action. Deterministic code **decides** whether it runs. Risk tiers, limits, and human approvals are enforced in code, never in the prompt.

## Status

Currently in **Phase 1 (Tool Design)** — no runtime code yet.

- [x] **Phase 0:** Mapped manual AWS deployment workflow (12 steps), 4-tier risk model, and Deployer vs. Runtime IAM identity split
- [x] **Phase 1 (Task 2):** Researched real AWS CLI & Docker commands (`ecr create-repository`, `docker build`, ECR login/tag/push, `docker logs`)
- [ ] **Phase 1 (Next):** Choose generic vs. specific tools, draft tool schemas, and document threats/guardrails
- [ ] **Phase 2+:** Project scaffolding and implementation

## Documentation

- [Design Document](./docs/design.md) — workflow, risk tiers, IAM identities, command research, and checkpoint log

## License

Apache License 2.0 — see [LICENSE](./LICENSE).
