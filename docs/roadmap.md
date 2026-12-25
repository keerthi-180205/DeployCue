# DeployCue Roadmap: from MVP to launched SaaS

> Target customer: small to mid-size startups that must or want to deploy on AWS and have no dedicated DevOps person.
> Timeline: about 26 weeks from 2026-12-28 (part-time pace; shift dates if needed, never skip an exit gate).
> Rule: a phase is finished only when its **exit gate** is met and its **checkpoint test** is passed.

## How the phases fit together

```
MVP (prove the technology)                 BETA (prove people want it)         LAUNCH (prove it earns money)
P0 -> P1 -> P2 -> P3                       P4 -> P5 -> P6                      P7 -> P8
design  agent  safety  end-to-end CLI      backend  customer access  hardening  billing, docs, launch
        core   layer   + evals + demo      platform + dashboard
                         |
                         +-- customer conversations start here and continue to the end
```

---

## Phase 0: Foundations and design (weeks 1-2)
**Goal:** a written design you can defend, and a ready workspace.
- Finish `docs/design.md` sections 4-5 (real commands, generic vs specific tools).
- Create the venv, project layout, linting and a test runner; commit.
- Decide the stack and record the reasons (see "Proposed stack" below).

**Exit gate:** design doc complete; empty project runs `pytest` and passes.
**Checkpoint test:** explain the 11-step workflow, risk tiers, two identities, and why the LLM proposes while code decides.
**You learn:** how an engineer thinks about deployment and risk before touching code.

## Phase 1: Agent core on the CLI (weeks 2-5)
**Goal:** an agent loop that can call tools and finish a task.
- The loop: model decides, tool runs, result returns, repeat, stop.
- Typed tools wrapping AWS and Docker: read-only ones first (read logs, check URL), then build, push, create ECR.
- Structured tool results (success, error, reason) so the model can reason about failures.
- Run against a small sample app (a tiny Flask app with a Dockerfile).

**Exit gate:** the agent builds and pushes the sample image to ECR on its own, and stops cleanly.
**Checkpoint test:** draw the loop; explain a tool's name, description, inputs and result; debug a broken tool call.
**You learn:** tool design, the agent loop, prompts for tools, structured outputs.

## Phase 2: Safety, approval and state (weeks 5-7)
**Goal:** the agent cannot do anything risky without a human.
- Risk tier on every tool; a **policy engine in code** that allows, blocks, or asks.
- Human approval prompt that states exactly what will happen, with cost estimate.
- Limits: max steps, max retries, timeouts, token and cost budget.
- Persisted run state and an append-only **audit log** (every proposal, decision, command, result).
- Secrets never reach the model (redaction of tool output and logs; credentials used outside the prompt).
- Prompt-injection tests: hostile text inside logs must not change behavior.

**Exit gate:** a Tier 3 or 4 action is impossible without approval, proven by tests; a crashed run can be resumed.
**Checkpoint test:** attack your own agent (injection in a log file, runaway retry loop) and explain why it holds.
**You learn:** guardrails, human-in-the-loop, least privilege, state machines, audit trails.

## Phase 3: End-to-end MVP, evals and demo (weeks 7-10)
**Goal:** repo to live URL, and a self-fix demo.
- Full flow: plan, approve, create infrastructure (EC2 + IAM role + security group), deploy, verify, report URL.
- Failure loop: diagnose from logs, propose a fix, approve, redeploy, verify. Roll back if it fails again.
- Teardown that removes everything created.
- **Evals:** a set of scripted scenarios (wrong port, missing env var, bad Dockerfile, crash on start, expired login) with pass/fail scoring.
- README, architecture diagram, 3-minute demo video.

**Exit gate (MVP done):** at least 80% of eval scenarios pass; zero orphaned resources after teardown; demo recorded.
**Checkpoint test:** live walkthrough of the whole system and a "what breaks if X fails" interview.
**Business track starts:** talk to 10-20 startup founders and developers; get 3-5 to try the MVP.

> **Decision point:** if the conversations show no real pull, adjust the target or scope before Phase 4.

## Phase 4: Platform backend (weeks 10-14)
**Goal:** the agent runs as a service, not on your laptop.
- API server, database, user accounts, organizations and roles.
- **Multi-tenant model:** every record belongs to an org; isolation tested.
- **Job queue and workers** so long deployments run in the background; resumable, with retries.
- Event streaming of progress and logs to clients.
- Deploy DeployCue itself (containers, CI pipeline, staging environment).

**Exit gate:** two test orgs run deployments at the same time and cannot see each other's data.
**Checkpoint test:** explain the request flow, the queue, tenant isolation and failure recovery.
**You learn:** backend architecture, queues, databases, multi-tenancy, CI/CD.

## Phase 5: Customer AWS access, dashboard and approvals (weeks 14-18) = PRIVATE BETA
**Goal:** outside users can safely connect their AWS and use the product.
- Onboarding: **cross-account IAM role** with an external ID, least-privilege template, no long-lived keys, connection test.
- Web dashboard: projects, deployments, live logs, history, cost shown before approval.
- Approval inbox plus email and Slack notifications; GitHub repo connection.
- Support for common startup stacks: environment variables and secrets, a database (RDS), domain and HTTPS.

**Exit gate:** 3-5 friendly startups complete a real deployment in their own AWS accounts.
**Checkpoint test:** threat-model the cross-account access; explain what an attacker with a stolen DeployCue session could do and how it is limited.
**You learn:** secure integrations, frontend basics, notifications, real-world AWS stacks.

## Phase 6: Hardening and reliability (weeks 18-22)
**Goal:** trustworthy enough to take money.
- Observability: structured logs, metrics, tracing, alerts, error tracking, status page.
- Cost guards per customer; kill switch; orphan-resource detector and cleanup.
- Eval suite in CI; track pass rate when prompts or models change; model fallbacks.
- Security review: secrets handling, dependency scanning, rate limits, penetration checks on the approval flow.
- Backups, data retention and deletion, incident runbook.

**Exit gate:** eval pass rate holds above target across two prompt/model changes; security review findings closed; alerts tested.
**Checkpoint test:** run a game-day: an incident is injected and you diagnose it from dashboards and logs.
**You learn:** reliability engineering, evals as regression tests, security practice.

## Phase 7: Billing, docs and launch readiness (weeks 22-25)
**Goal:** people can sign up, pay and succeed alone.
- Pricing and plans, Stripe billing, usage limits, invoices.
- Self-serve onboarding, docs, FAQ, quickstart, and an in-app help path.
- Legal basics: terms, privacy policy, data-processing terms, security page.
- Landing page, analytics, support inbox.

**Exit gate:** a new user goes from sign-up to a live deployment and a paid plan without your help.
**Checkpoint test:** fresh-user test with someone who has never seen the product.

## Phase 8: Public launch and iteration (week 26 onward)
**Goal:** first paying customers and a feedback loop.
- Launch on founder communities and your network; personal outreach to beta users.
- Weekly metrics: signups, activated deployments, success rate, cost per deployment, churn.
- Roadmap driven by customer problems, not by guesses.

**Exit gate:** first paying customers; deployment success rate and gross margin tracked.

---

## Proposed stack (to confirm in Phase 0, reasons recorded in design.md)
| Area | Proposal | Why |
|---|---|---|
| Language | Python 3.12 | Your base language; boto3 is first-class |
| Agent | Claude via the Anthropic SDK / Agent SDK | Tool use and permission hooks fit the approval design |
| AWS access | boto3 for actions, generated Terraform for infrastructure plans | Terraform gives a reviewable plan/diff for approvals; to be validated in Phase 3 |
| Backend | FastAPI + PostgreSQL + a job queue | Simple, well documented, good fit for Python |
| Frontend | React / Next.js | Standard for dashboards |
| Hosting | AWS (ECS Fargate or similar) | Dogfooding; we know it |
| Payments | Stripe | Standard |

## Biggest risks
1. **Scope creep:** every phase has an exit gate; new ideas go to a backlog.
2. **Customer trust:** the whole safety design (Phases 2, 5, 6) exists for this.
3. **Agent reliability:** evals from Phase 3 are what keep it honest.
4. **Time:** 26 weeks is tight for one part-time builder. If a phase runs long, we cut features, not safety.
5. **Demand:** customer conversations from Phase 3 on decide whether to continue as planned.
