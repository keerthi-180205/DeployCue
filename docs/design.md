# DeployCue Design Document

> Written by me, in my own words. Update it at every checkpoint.
> Status: Phase 0 complete -> Phase 1 (tools)

---

## 1. Project goal
DeployCue is an agentic system that automates the process of deploying software products to a cloud server using agentic AI workflows, reducing the manual intervention required for deployment.


## 2. Core principle
The LLM can only **propose** an action. The code **decides** whether it runs. The rules (tiers, approval, limits) are enforced in code, not in the prompt, because a prompt can be tricked by prompt injection and code cannot be talked out of a check. The agent can never approve its own actions. Approval comes from a human through a channel the model does not control.


---

## 3. Manual deployment workflow (Phase 0)

Risk tiers:
- **Tier 1: Read-only.** Looks, changes nothing. Agent runs freely.
- **Tier 2: Reversible / low cost.** Can be undone cheaply. Logged.
- **Tier 3: Costly or exposing.** Spends money or opens access. Needs approval.
- **Tier 4: Destructive / irreversible.** Deletes things. Needs approval with a clear summary.

| # | Step | Tier | Needs approval? | Why? | What can go wrong? |
|---|------|------|-----------------|------|--------------------|
| 1 |Creating IAM User in AWS |Tier 3 |Yes, and done by a human admin, not the agent | This action creates a new identity that can access AWS resources, so it grants access. | If the user is created with excessive permissions, it can lead to a security breach. |
| 2 |AWS Configuration (`aws configure`) |Tier 2 (secrets boundary) |Human-only | This action saves the credentials on the local machine so the tools can act as the deployer. It changes nothing in AWS. | The secret keys can leak into logs, the repo or the LLM prompt. The agent must use the credentials without ever seeing them. |
| 3 |ECR Repository Creation |Tier 2 |No (runs freely, logged) |This repository is used to store Docker images. It is cheap and can be deleted. |The repository name may already exist, the region may be wrong, or the deployer may lack permission. |
| 4 |Building Docker Image |Tier 2 |No (runs freely, logged) |Packaging the entire project into a single Docker image, so it can run in any environment. It happens locally. |Adding unnecessary files increases the image size. Secrets such as a `.env` file can get baked into the image, and they leak once the image is pushed to ECR. |
| 5 |Pushing Docker Image to ECR |Tier 2 |No (runs freely, logged) |This action pushes the built Docker image to the ECR repository. It adds only small storage cost. |The login to ECR may have expired, the tag may be wrong, an existing tag may be overwritten, or the network may drop. |
| 6 |Creating EC2 Instance in AWS |Tier 3 |Yes |This instance is used to host the application, and it costs money while running. | Choosing an oversized instance or forgetting to stop it leads to extra cost. The instance also needs an IAM role to pull the image from ECR. |
| 7 |Allowing inbound traffic in AWS |Tier 3 |Yes |This action adds a security group rule that allows a port for the application, which exposes it to the internet. |Opening the port to the whole internet (0.0.0.0/0) or opening the SSH port exposes the server to attacks. |
| 8 |Deploying the Docker image to EC2 Instance |Tier 2 |No (runs freely, logged) |This action pulls the image from ECR and runs the container on an instance that already exists. It can be undone by stopping the container. |Docker may be missing on the instance, the port may not match, the image may fail to pull without the role, or the app may crash on start. |
| 9 |Verifying the running application |Tier 1 |No (runs freely) |This action checks the public IP or URL and the health of the app. It is read-only and changes nothing. |A running container does not prove a working app. The port may be closed, the health check may fail, or the app may return errors. |
| 10a |Reading logs |Tier 1 |No (runs freely) |This action reads the container and instance logs to find out why a deployment failed. It is read-only. |Logs may contain secrets, and they may contain text that tries to instruct the agent (prompt injection). The agent must treat logs as data, never as instructions. |
| 10b |Rolling back |Tier 2 |No (runs freely, logged) |This action runs the previous working image again, so the app returns to the last good version. |There may be no previous good version, or the rollback may fail the same way. The agent must also have a retry limit so it does not loop forever. |
| 11 |Deleting the services |Tier 4 |Yes, with a clear summary of exactly what will be deleted |This action removes resources such as the EC2 instance, the repository and the security group. It cannot be undone, but it stops the cost. |The wrong resources may be deleted, data on the instance is lost, or resources are left behind and keep costing money. |

### Notes on identities
There are two different identities. The deployer builds and ships things. The runtime keeps the app running, so it must be as small as possible.

| Identity | Type (user / role) | Used by | What permissions it needs |
|----------|--------------------|---------|---------------------------|
| Deployer | IAM user (keys on the local machine). A role with temporary credentials is better later for the SaaS. | DeployCue, while deploying | Create and push to ECR, create EC2 instances, edit security group rules, read logs. No admin access. |
| Runtime | IAM role attached to the EC2 instance (temporary credentials, no keys stored on the server) | The EC2 machine and the app, all the time | Read-only: pull images from ECR, and read the config the app needs. It cannot create or delete anything. |

If one identity with full power did both jobs, anyone who hacks the running app would get the power to create or delete everything in the account.

### Things the agent must never see or do
<!-- e.g. secrets, ... -->
- AWS access key and secret key
- Passwords and `.env` files (app secrets)
- Any Tier 3 or Tier 4 action without human approval (the agent can never approve its own actions)

---

## 4. Research: real commands (Phase 1, Task 2)

| Step | Command | Inputs | Returns | What can fail |
|------|---------|--------|---------|---------------|
| Create ECR repository | `aws ecr create-repository --repository-name <name> --region <region>` | `repository-name` (req), `region`, `registry-id`, `tags`, `image-tag-mutability` | `registryId`, `repositoryName`, `repositoryArn`, `repositoryUri` | Exists, invalid name, no permission, quota limit, bad region/creds |
| Build Docker image | `docker build -t <name>:<tag> -f <Dockerfile> <path>` | `path` (req), `tag`, `file`, `platform` | Exit code, build logs, local image ID | Daemon down, missing Dockerfile/path, `RUN`/syntax error, pull fail, wrong arch, `.env` leak |
| Push image to ECR | `aws ecr get-login-password --region <region> \| docker login --username AWS --password-stdin <registry>`, `docker tag <local> <repo-uri>:<tag>`, `docker push <repo-uri>:<tag>` | `region`, `registry`, `local-image`, `repo-uri`, `tag` (all req) | Exit code, push logs, image digest | No/expired creds (12h token), wrong region/URI, no permission, network drop, immutable tag exists |
| Read container logs | `docker logs --tail <n> <container>` (optional: `--since <time>`) | `container` (req), `tail`, `since`, `timestamps` | Exit code, stdout/stderr log lines | Missing container, daemon down, huge output, secret leak, prompt injection |

Sources I used:
- AWS CLI v2 `ecr create-repository`: https://docs.aws.amazon.com/cli/latest/reference/ecr/create-repository.html
- Docker `image build`: https://docs.docker.com/reference/cli/docker/image/build/
- AWS ECR pushing a Docker image: https://docs.aws.amazon.com/AmazonECR/latest/userguide/docker-push-ecr-image.html
- Docker `container logs`: https://docs.docker.com/reference/cli/docker/container/logs/

---

## 5. Design decision: one generic tool vs many specific tools

**My choice:**

| Point | Option A: generic `run_command` | Option B: many small tools |
|-------|---------------------------------|----------------------------|
| Control | | |
| Approval | | |
| Audit | | |
| Prompt injection | | |
| Effort to build | | |

**My reasoning (5-8 lines):**


---

## 6. Draft tools (Phase 1, Task 4)

| Tool name | Inputs | Output | Tier |
|-----------|--------|--------|------|
| | | | |
| | | | |
| | | | |

---

## 7. Threats and guardrails
<!-- Fill in as we learn. Examples to cover: prompt injection, secret leaks, infinite fix loops, half-finished state, running a step twice. -->

| Threat | How it could hurt us | Guardrail |
|--------|----------------------|-----------|
| | | |

---

## 8. Open questions
<!-- Things I don't understand yet. Ask the mentor. -->
-

---

## 9. Checkpoint log

| Checkpoint | Date | Result | Gaps to fix |
|------------|------|--------|-------------|
| Phase 0: workflow | 2026-12-20 | Complete | SSM vs. SSH decision for EC2, scoped `iam:PassRole` note |
