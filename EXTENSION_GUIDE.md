# Enterprise Frontend Starter — Team Extension Guide

Audience: developers and AI coding agents building features on top of the existing frontend starter.
Read `AGENTS.md` first. This guide is not authorization to access Azure or deploy.

## 1. What the foundation provides

The initial deliverable is a bare front page with a minimal HTML/CSS/TypeScript/Vite setup, shared
VS Code settings, formatting, linting, type checks, test tooling, npm scripts and Azure DevOps
deployment automation for Azure App Service. There is no required catalog, application registry,
menu, dashboard, search, filter, shared business logic or integration mechanism. Teams implement
only their own approved requirements. Do not invent a feature just to demonstrate the starter.

The actual repository is authoritative for paths and scripts. The following examples are guidance,
not a requirement to create directories or move working files.

## 2. Start every task by inspecting the existing implementation

1. Read the root and applicable nested `AGENTS.md`, this guide, README, relevant architecture
   decisions, package scripts, source and tests. Inspect `git status` and preserve unrelated
   changes.
2. Identify the team's requirement, existing implementation, impacted files and the smallest
   adequate change. For significant work, state the proposed design, risks and assumptions.
3. Reuse existing types, styles, helpers and components if they exist. Do not re-scaffold, run a
   project generator over the repository, replace the build tool or copy the initial template over
   team work.
4. Add only the code and tests needed. Keep the scope focused, review the diff and update affected
   documentation.
5. Run the local checks and production preview. Report actual results, assumptions and any external
   verification required.

## 3. Where new code belongs

| Change                            | Approach                                                                                                                                                          |
| --------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Edit the landing page             | Modify existing HTML and styles; use TypeScript only when behavior requires it.                                                                                   |
| Add a new page                    | Follow existing navigation and Vite entry patterns; configure additional HTML entry points only if needed. Verify direct URLs and refresh on the production host. |
| Add a team-specific feature       | Use a small cohesive feature module under `src/` if complexity warrants; keep the entry point thin.                                                               |
| Add reusable UI                   | Extract a component only when there is a demonstrated reuse or clarity benefit.                                                                                   |
| Add styles/assets                 | Use the existing CSS conventions and approved assets. Scope feature styles; avoid unrelated global changes.                                                       |
| Add tests                         | Follow Vitest and Playwright conventions and exercise real behavior, not generated code.                                                                          |
| Change shared tooling or pipeline | Obtain maintainer review and preserve all quality gates and release invariants.                                                                                   |

Do not add empty directory hierarchies, abstract base classes, global stores, generic services or
plugin frameworks for anticipated future work. Prefer semantic HTML and native browser APIs. Add
dependencies only with a concrete need and review their security, maintenance and license.

## 4. Team ownership and architecture boundaries

The starter can support different teams, but the choice between a common repository/deployment and
independent copies is intentionally not prescribed. Follow the actual ownership model agreed by
maintainers. In a shared repository, keep feature changes scoped to the owning team's modules and
coordinate shared configuration changes. In separate repositories, inherit the starter conventions;
do not require a centralized registry or runtime coupling. If isolation, shared authentication,
backend APIs, persistence, microfrontends or independent deployment becomes a real requirement,
propose an architecture decision for approval before implementing it.

Remain static-first by default. Do not add a framework, server, database, identity system or cloud
service without approval. Never put credentials or private data in browser assets or Vite
environment variables. UI visibility is not access control. Use approved identity and backend
services when required, not custom authentication or privileged operations in browser code.

## 5. Local development and validation

The initial page lives in `index.html`, with styles in `src/styles/base.css` imported by
`src/main.ts`. Use the actual scripts in `package.json`. The standard workflow from a clean checkout
is:

```sh
npm ci
npm run dev
```

Before submitting a change:

```sh
npm run format
npm run check
npm run test:e2e:ci
```

Run additional security/accessibility checks specified by the repository. Validate the built output:

```sh
npm run build
npm run preview
```

Open the HTTP URL printed by Vite (typically localhost:4173), not `dist/index.html` via `file://`.
Never edit generated files, and never use Vite preview as the production server. Check that HTML and
assets load, browser console has no unexpected errors, and the new feature behaves correctly. Test
relevant keyboard interactions, responsive layouts, error paths and regressions. The baseline has no
application logic to unit-test. Playwright covers the page, and Vitest runs the existing
pipeline-helper tests with coverage. Add meaningful application unit tests in `tests/unit/` as you
introduce logic. Use `npm run test:e2e` if you want to build and run the browser suite in one
command.

## 6. Git and deployment contract

Use short-lived feature/fix branches from `dev` and PRs into protected `dev`. The protected `main`
branch is reserved for approved dev promotions. Maintain formatting, linting, type checking, tests,
build and security gates; local hooks supplement rather than replace mandatory Azure Repos branch
policies.

Successful dev CI creates the immutable release artifact. The main release resolves the exact
promoted dev revision, verifies provenance and checksum, deploys that same artifact to staging,
validates it, swaps to production and verifies the result. No rebuilding, direct production
deployment, bypassing checks, or editing generated artifacts. Follow `AZURE_DEVOPS_BRANCH_SETUP.md`
and `AZURE_APP_SERVICE_SETUP.md` for administrator steps.

AI agents have no Azure DevOps or App Service access. Do not request credentials, authenticate
remotely, provision resources, push changes or perform deployments. Implement and locally test
source/configuration/scripts; report remote execution and administrator setup as unverified until
evidence is provided.

## 7. Completion checklist

- Requested requirement implemented without speculative features or unrelated rewrites.
- Existing team functionality and shared development/deployment tooling preserved.
- New behavior tested; applicable local checks executed and results recorded.
- Relevant documentation updated; dependencies and architecture changes justified and reviewed.
- Assumptions, blockers, unrun checks and manual administrator actions disclosed.

## 8. Reusable prompt for another AI

> Read AGENTS.md, EXTENSION_GUIDE.md, README and the relevant existing code and tests. Build on the
> existing frontend starter; do not re-scaffold or add features not requested. Implement this team's
> requirement: [describe requirement]. Follow the established source conventions, quality tooling
> and CI/CD contract. Reuse existing code where appropriate and introduce new modules only when
> needed. Preserve existing team work. Run applicable local checks and production-preview tests,
> update documentation, and report actual results, assumptions and blockers. Assume no Azure access.
> Obtain maintainer approval before changing shared architecture, dependencies that alter the stack,
> or deployment behavior.
