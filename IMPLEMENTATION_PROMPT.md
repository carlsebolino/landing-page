# Implementation prompt — Enterprise Frontend Starter

Use this prompt to initialize the repository or implement the first delivery increment. Read the repository-root `AGENTS.md` before making changes. Treat it as the persistent engineering standard; this prompt defines the initial project scope and acceptance criteria. For subsequent team development, use `EXTENSION_GUIDE.md` and `AGENTS.md`; do not repeat initial scaffolding.

## Role and objective

Act as a senior software engineer and Azure DevOps engineer. Design and implement a maintainable frontend starter with a bare landing page, standardized development tooling and production-ready deployment automation for other teams to extend. Keep the solution proportionate to the requirements; prefer established tooling over custom infrastructure.

Inspect the existing repository, dependencies, CI configuration and documentation first. Preserve working conventions where compatible. If the repository is empty, scaffold the project using the defaults below. Before editing, identify the architecture, planned file changes, implementation order, assumptions and risks. Then implement, test and document the solution; do not stop at a proposal.

## 1. Product scope

Deliver only a minimal, responsive, accessible front page and the engineering foundation on which other teams can implement their own requirements.

- One semantic HTML page with a neutral title and, if useful, one short placeholder sentence. Minimal CSS for readable responsive layout and visible focus. No invented branding.
- A minimal TypeScript entry point only as needed for styling or initialization. No application-specific logic or synthetic features to demonstrate the stack.
- Working development, production build, local preview, code quality tools, tests and deployment automation.
- No catalog, application cards, search, filters, registration mechanism, dashboards, menus, sample business data or links to other applications. Do not create abstractions or empty directories for hypothetical features.
- Other teams extend the existing source directly with their approved requirements. Do not prescribe whether future work uses separate repositories or a shared repository; the maintainer decides ownership and release boundaries when needed.

The baseline is a frontend starter, not a runtime integration platform, reverse proxy, API gateway, or business application. Do not build a plugin system, shared backend or authentication system speculatively. Preserve legitimate existing team work; if revising an earlier scaffold, remove only the unwanted catalog/demo functionality and its exclusive dependencies, tests and documentation. Do not re-scaffold.

## 2. Architecture and technology

Default to a static-first frontend: semantic HTML, CSS, vanilla TypeScript and Vite. Use npm, a committed lockfile, and a supported Node.js LTS version pinned consistently across local tooling and CI. Select compatible stable tool versions and verify them from official documentation. Use browser APIs and small composable modules before adding dependencies.

Do not add React, Angular, Vue, Python/Flask, a custom HTTP server, database, state-management framework, session implementation or microservices without a demonstrated need and an approved architecture decision. If the existing repository already has a justified stack, document deviations rather than replacing it wholesale.

Deploy to **Azure App Service**, not the separate Azure Static Web Apps product. For a new unconstrained deployment, assume Windows App Service/IIS serving static files directly (no Node runtime needed in production). Include a minimal, tested IIS `web.config` if required for default documents, content types, security headers or caching. If the organization uses Linux App Service, document and implement a supported static serving approach with a pinned, maintained server or approved container; package all runtime requirements in CI and never use a Vite development/preview server in production. Do not create Azure resources or change existing hosting without authorization.

Hosting plan: prefer reusing an approved existing Windows Standard-or-higher App Service plan with adequate capacity and workload-sharing approval. For a new plan, default to Standard S1 with one instance and one `staging` slot on the same plan; confirm SKU availability, cost, region, security and reliability requirements. Do not provision a separate dev plan or Premium by default. Use `AZURE_APP_SERVICE_SETUP.md` as the administrator runbook. Keep release configuration compatible with Windows/IIS static serving, no remote build, no startup process, explicit slot swap, and approved access to app and SCM endpoints. Choose a consistent ZIP or run-from-package mode and test deployment identity compatibility with disabled basic authentication.

Keep secrets, privileged operations and private data out of browser assets. If access restriction is needed, prefer Microsoft Entra ID via App Service Authentication, subject to organizational requirements; enforce it at the hosting layer, not by hiding UI elements. Decide whether the deployed application is public or internal before production activation. Do not enable anonymous production access by default without a confirmed access policy.

## 3. Suggested repository structure

Adapt the layout to the repository; avoid empty directories and gratuitous abstractions.

```text
/
  AGENTS.md
  IMPLEMENTATION_PROMPT.md
  EXTENSION_GUIDE.md
  AZURE_DEVOPS_BRANCH_SETUP.md
  AZURE_APP_SERVICE_SETUP.md
  README.md
  package.json
  package-lock.json
  index.html
  src/
    main.ts
    styles.css
  public/
  tests/
    unit/
    e2e/
  .vscode/
    settings.json
    extensions.json
  .husky/
  .editorconfig
  .gitignore
  .prettierrc.json
  .prettierignore
  eslint.config.js
  stylelint.config.*
  tsconfig.json
  vite.config.ts
  azure-pipelines-ci.yml
  azure-pipelines-release.yml
  pipelines/
    templates/
    scripts/
  docs/
    architecture.md
    azure-devops-setup.md
    release-runbook.md
```

Keep shared pipeline checks consistent with local commands. Avoid placing generated output, private configuration or dependencies in Git. Include hosting-specific files in the actual deployment package, not just the source repository.

## 4. Developer experience and quality gates

Configure Prettier for HTML, CSS, TypeScript/JavaScript, JSON, Markdown and YAML; ESLint with TypeScript support for code; Stylelint for CSS; strict TypeScript checks; EditorConfig for consistent encoding, indentation and line endings. Prevent formatter/linter conflicts. Commit VS Code workspace settings for the local tools, format-on-save, and appropriate code actions; recommend Prettier, ESLint, Stylelint and EditorConfig extensions without requiring global installations.

Provide these stable npm commands (actual script implementations may vary):

| Command | Required behavior |
| --- | --- |
| `npm ci` | Clean lockfile-based dependency installation |
| `npm run dev` | Local development server |
| `npm run format` | Apply repository formatting |
| `npm run format:check` | Check formatting without writing |
| `npm run lint` | Check code and CSS without writing; fail on warnings under the agreed policy |
| `npm run lint:fix` | Apply safe lint fixes locally |
| `npm run typecheck` | Strict compiler checks without emitting |
| `npm run test` | Non-interactive unit tests (Vitest) |
| `npm run test:e2e` | Non-interactive Playwright tests |
| `npm run build` | Production build |
| `npm run preview` | Serve the production build locally for inspection (not a production server) |
| `npm run check` | Formatting, lint, typecheck, unit tests and production build; fail fast |

Use Husky and lint-staged (or a documented equivalent) for fast staged-file checks before commit. A pre-push hook may run `npm run check`. Make hooks work on supported Windows and Linux developer environments, with clear installation instructions and CI-safe hook handling. CI, not hooks or VS Code, is the final enforcement boundary.

Unit-test real logic and pipeline helpers where present; configure Vitest without inventing application logic or meaningless tests solely to satisfy coverage. End-to-end test the bare page over HTTP using the production build, including expected heading, asset loading, responsive layout and absence of unexpected browser errors. Document an explicit no-unit-tests policy for a logic-free baseline, and require meaningful unit tests when logic is added. Run automated accessibility checks and document their limitations. Publish test results and useful failure diagnostics. Set meaningful coverage expectations for core logic (initial target: 80% lines and branches where practical), not arbitrary coverage of generated code; justify any exceptions. Configure dependency/security scanning with an explicit severity policy, documented exceptions and review dates; do not automatically upgrade packages during CI.

## 5. Git and Azure Repos governance

Assume Azure DevOps Services and Azure Repos Git unless existing infrastructure says otherwise. Use `feature/*`, `fix/*`, `chore/*` or similar short-lived branches targeting protected `dev`; promote `dev` to protected `main` by PR. Keep both long-lived branches. Do not push directly, force-push or bypass policies. Require a reviewer independent of the author, resolved comments, automatic required build validation and revalidation when the target changes. Configure these policies outside YAML and document how administrators apply them. Restrict policy bypass and pipeline administration.

For `main`, require a custom blocking PR validation/status check that verifies the source ref is `refs/heads/dev`, that the proposed merge tree equals the source `dev` commit tree, and that a successful retained `dev` CI artifact exists for that exact source commit. Restrict `main` to no-fast-forward merge commits so the second parent identifies the promoted source revision. Do not squash/rebase promotions. Reconcile `main` changes back into `dev` and rebuild before promotion if trees differ. Do not delete the `dev` branch when completing a PR. Bootstrap initial branch history under explicit administrator control.

Use the companion `AZURE_DEVOPS_BRANCH_SETUP.md` as the administrator runbook. Reconcile it with the implemented pipeline names, IDs and main provenance gate; preserve it or incorporate it into `docs/azure-devops-setup.md` with an accurate cross-reference. Require Automatic, Required build validation with no path filters and immediate expiration on target updates for both branches. Default to one independent reviewer on dev and two on main (subject to team policy); reset approvals on new source changes, disallow self-approval and unresolved negative votes, and require comment resolution. Recommend squash for dev, basic merge only for main. Restrict bypass permissions and require maintainer review of pipeline and quality-gate changes. Include a safe branch-policy acceptance checklist. Never claim branch policies are configured merely because YAML exists.

Azure Repos PR validation must be configured as branch policies, not assumed to work via a YAML `pr:` trigger. Do not give untrusted PR validation jobs Azure deployment credentials or write-capable service connections.

## 6. Build once, promote the same artifact

Implement two YAML pipelines and reusable templates/scripts. Assume the agent has no access to Azure DevOps/Azure Repos, Azure Portal, service connections, remote pipeline runs or App Service. Document pipeline registration and all administrator steps instead of attempting remote access. Use configurable infrastructure identifiers, do not request credentials, and locally test scripts with fixtures/mocks where practical. The human administrator registers pipelines and verifies live deployments. No live deployment is authorized by this prompt.

### CI: `azure-pipelines-ci.yml`

- Trigger on updates to `dev`. Register the validation pipeline as a required branch policy for PRs into `dev` and `main` (use a dedicated main PR provenance check if simpler).
- Use a clean checkout and pinned toolchain. Run `npm ci`, formatting, lint, typecheck, unit tests, production build, browser/accessibility smoke checks and dependency/security checks. Test the production output, not only the development server. PR builds validate but never publish a release-eligible artifact.
- On a successful non-PR run for `refs/heads/dev` only, create `app.zip` from the tested production output with the correct archive root (e.g. `index.html` at root). Include a public non-sensitive build marker such as `version.json` or equivalent generated before testing/packaging.
- Publish the package and a separate release manifest containing repository identity, source branch, commit SHA, Git tree SHA, CI definition ID, run ID, artifact name, UTC build time, and SHA-256 of the final ZIP. Do not place the ZIP's own digest inside itself. Publish only after required checks pass; downstream checks must still require the entire run result to be `succeeded`.
- Retain eligible artifacts for the organization's release and rollback windows; document retention leases or equivalent. Cache dependencies for performance, never use caches as release artifacts. Record security/test results and coverage.

### Release: `azure-pipelines-release.yml`

- Trigger automatically on completed PR merges into `main` (CI branch trigger on `main` plus protected branch policies); no pipeline-completion trigger that releases `dev` directly. Disable unintended UI schedules or triggers. Do not deploy from PRs, tags, feature branches or arbitrary manual refs. Allow authorized retries only for an explicitly selected eligible `main` revision.
- Resolve the source commit from the expected two-parent promotion merge, corroborate its source branch using Azure Repos completed PR metadata and verify the `main` and promoted `dev` Git trees are identical. Use full Git history when required; never infer the candidate from the current `dev` HEAD.
- Query the trusted CI definition in the correct project/repository for completed, successful runs with branch `refs/heads/dev` and exact `sourceVersion`. Verify the manifest, run identity, tree and package digest. Select a deterministic eligible run (e.g. highest run ID among verified successful runs for the exact commit) once, record the selected ID and download by that explicit run ID. Never select `latest successful dev` without commit matching. Missing, expired, malformed or mismatched provenance blocks deployment. A retry must reuse its recorded artifact or require explicit audited reselection of an eligible run. No rebuilding, repackaging or npm install in the release pipeline.
- Use an Azure Resource Manager service connection with workload identity federation where supported, least privilege and explicit pipeline authorization. Keep secrets in authorized variable groups/Key Vault. Map `System.AccessToken` only for required Azure DevOps metadata reads; never log tokens. Protect pipeline templates, deployment environments, service connections and artifact access from unauthorized edits.
- Use a protected Azure DevOps environment with an exclusive lock covering staging deployment, validation, swap and production verification as one serialized deployment transaction (including rollback). Configure approval/checks outside YAML according to the organization's release policy; default to automatic promotion after gates succeed unless mandatory approval applies. Check for superseded releases after acquiring the lock and immediately before swap; skip or fail stale runs. Prevent older retries from overwriting newer successful production releases. All deployment paths must respect the same lock.
- Download and verify the exact ZIP, deploy to the named App Service `staging` slot (for example `AzureWebApp@1`), and disable remote build and slot auto-swap. Do not deploy directly to production. Configure compatible slot-specific settings, authentication, network access, warm-up and cache behavior in advance. Require Standard tier or another slot-capable App Service plan; follow the cost-conscious S1/reuse policy and administrator runbook in `AZURE_APP_SERVICE_SETUP.md`.
- Verify staging readiness with bounded retries, HTTP status, expected page/content, static assets and the expected version marker. Use an authorized smoke-test identity or network path when access is restricted. A generic 200 response, login page or stale build is not a pass.
- Only after all gates pass, explicitly swap `staging` into `production` (for example `AzureAppServiceManage@0`). Run production smoke checks against the expected artifact identity. Record deployment evidence, including the previous and new versions, build/run IDs, digest, merge SHA, swap outcome and smoke results.
- On a confirmed post-swap regression, halt subsequent deployments and execute the approved rollback procedure: swap back only if the previous known-good version is still in staging and the transaction has exclusive control; verify production afterward. Otherwise redeploy the retained previous artifact via staging and swap, with appropriate approval. For ambiguous swap outcomes, inspect actual slot versions before acting. Never blindly swap twice or overwrite the last known-good slot. Document manual rollback and alerting.

Use one immutable package for the release. If stage/prod configuration differs, use approved runtime/slot configuration rather than environment-specific Vite rebuilds. Static browser config is public; never embed secrets. Do not introduce runtime configuration until a real requirement justifies it.

## 7. Deliverables and documentation

Deliver the working starter, tests, dependency lockfile, shared editor configuration, git hooks, both functional pipeline YAML definitions and supporting scripts with tests for artifact resolution and verification. Include a README with clean setup, command reference, contribution workflow, team extension instructions, hosting assumptions and troubleshooting. Document architecture decisions, Azure setup (branch policies, pipeline IDs, environment checks, service connection, app/slot settings, retention and access), and release/rollback runbook. Reconcile `AZURE_APP_SERVICE_SETUP.md` with the actual pipeline parameter names, deployment mode, authentication and network requirements; link it from README. Use placeholders for unknown organization-specific values; fail with useful errors if required settings are absent.

Maintain `EXTENSION_GUIDE.md` and link it from README. Reconcile it with actual file paths, source conventions and npm scripts. Document how teams add their own pages, features, styles and tests, preserve shared quality gates, and validate changes locally. Do not introduce integration contracts or a plugin mechanism. Add or preserve `npm run preview` for testing built output via HTTP; never use it for production hosting.

Reference official Azure and tool documentation for version-sensitive implementation details. Do not pretend YAML creates administrator-configured policies or Azure resources. Infrastructure as code is welcome if specifically approved; otherwise provide actionable configuration instructions.

## 8. Acceptance criteria

- A clean checkout can install, run, format, lint, type-check, test and build using documented commands; no secrets or machine-specific paths are required for local tests.
- The baseline contains only the bare front page, without catalog, sample apps, search, filtering or speculative functionality. The page loads correctly via HTTP from the production build across supported viewport sizes; meaningful controls, if any, are keyboard accessible.
- PR validation fails for formatting, lint, type, test or build failures. `dev` CI publishes a release artifact only after every required gate passes.
- A valid `dev` to `main` promotion resolves exactly the artifact from the promoted source commit even if `dev` has advanced. Mismatched commit/tree/hash, failed CI, missing artifact and stale release scenarios block or safely skip deployment.
- A main promotion deploys the unchanged ZIP into staging, verifies its identity, swaps once and verifies production. A staging failure never swaps. A production failure follows the controlled rollback runbook. Test these conditions with mocks or a non-production environment before enabling production.
- No custom backend/authentication or unnecessary framework is introduced. Documentation and `AGENTS.md` reflect the actual implementation.

## 9. Completion report

Report implemented functionality, architectural decisions and deviations, files changed, exact commands executed and results, unverified checks and blockers, required Azure administrator actions, and remaining risks. Never claim live Azure deployment, PR policy enforcement, smoke checks or security approval unless actually verified. Assume no access to Azure DevOps, Azure Portal or deployed environments. Implement configurable YAML/scripts and local tests; the administrator registers pipelines, configures Azure and verifies live execution. Do not request credentials or attempt remote authentication. Do not push, merge, provision cloud resources or activate production without explicit authorization.

## 10. Official implementation references

- Azure Repos branch policies: https://learn.microsoft.com/en-us/azure/devops/repos/git/branch-policies
- Azure Pipelines resources and artifact selection: https://learn.microsoft.com/en-us/azure/devops/pipelines/process/resources
- Download a specific pipeline artifact: https://learn.microsoft.com/en-us/azure/devops/pipelines/tasks/reference/download-pipeline-artifact-v2
- App Service CI/CD and slot swap tasks: https://learn.microsoft.com/en-us/azure/app-service/deploy-azure-pipelines
- App Service slot configuration: https://learn.microsoft.com/en-us/azure/app-service/deploy-staging-slots
- App Service package deployment: https://learn.microsoft.com/en-us/azure/app-service/deploy-zip
- App Service configuration: https://learn.microsoft.com/en-us/azure/app-service/configure-common
- Codex repository guidance: https://learn.chatgpt.com/docs/agent-configuration/agents-md
