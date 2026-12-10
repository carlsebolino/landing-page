# Enterprise Frontend Starter

A bare, accessible front page with shared development tooling and Azure release automation. Teams
add their own approved features on this foundation.

## Technology and hosting

- Semantic HTML, modular CSS, and strict vanilla TypeScript
- Vite 8 with Node.js 26.13 LTS and npm 12.2
- Vitest for unit and pipeline-script tests; Playwright and axe-core for browser/accessibility tests
- Windows Azure App Service with IIS serving the static build
- Azure Repos and two Azure Pipelines definitions for protected dev-to-main promotion

There is no frontend framework, backend, database, runtime Node server, proxy, or browser-side
access control. Production access policy is intentionally unresolved; an administrator must choose
and configure the appropriate App Service Authentication/Entra ID policy before activation.

## Local setup

Prerequisites:

- Node.js `26.13.0` (see `.nvmrc`)
- npm `12.2.3` (declared in `packageManager`)

```sh
nvm use
npm ci
npx playwright install chromium
npm run dev
```

Vite prints the local development URL, normally `http://localhost:5173`.

## Preview the production build

```sh
npm run build
npm run preview
```

Open the URL Vite prints, normally `http://localhost:4173`, to test the built files in `dist/`.
`npm run test:e2e` builds the app and starts its own preview server. Use the App Service staging
slot to verify IIS headers, caching, and authentication.

## Commands

| Command                 | Purpose                                                |
| ----------------------- | ------------------------------------------------------ |
| `npm run dev`           | Start the local Vite development server                |
| `npm run format`        | Apply Prettier formatting                              |
| `npm run format:check`  | Verify formatting without changing files               |
| `npm run lint`          | Run ESLint and Stylelint with zero warnings            |
| `npm run lint:fix`      | Apply safe ESLint and Stylelint fixes                  |
| `npm run typecheck`     | Run strict TypeScript checks without emitting          |
| `npm run test`          | Run deterministic unit and pipeline-script tests       |
| `npm run test:coverage` | Run tests with enforced core-logic coverage            |
| `npm run test:e2e`      | Build, serve, and test production output in Chromium   |
| `npm run test:e2e:ci`   | Serve and test the existing production build           |
| `npm run build`         | Produce the static `dist/` package                     |
| `npm run preview`       | Serve the existing production build locally            |
| `npm run check`         | Run formatting, lint, types, coverage, and build gates |

Run `npm run check` followed by `npm run test:e2e:ci` before opening a pull request. Automated axe
checks do not replace the manual accessibility review in
[docs/accessibility.md](docs/accessibility.md).

## Extending the starter

Edit `index.html` for the page and `src/styles/base.css` for its styles. The TypeScript entry
imports the stylesheet. The [team extension guide](EXTENSION_GUIDE.md) covers where to add features
and tests as requirements arise.

The baseline page has no application logic to unit-test. Playwright checks it over HTTP. Vitest runs
pipeline-helper tests with coverage and discovers tests in `tests/unit/` when teams add application
logic.

## Contribution flow

1. Branch from `dev` using `feature/*`, `fix/*`, or `chore/*`.
2. Make a focused change with tests and documentation.
3. Let Husky/lint-staged run fast staged checks; the pre-push hook runs `npm run check`.
4. Open a PR into protected `dev`; obtain independent review and passing required CI.
5. Promote `dev` to `main` only with a protected, no-fast-forward PR after the exact dev CI artifact
   is retained and eligible. Never delete `dev` on completion.

Hooks are convenience checks. Azure branch policies and CI are the enforcement boundary. See
[docs/azure-devops-setup.md](docs/azure-devops-setup.md) and the detailed administrator checklist in
[AZURE_DEVOPS_BRANCH_SETUP.md](AZURE_DEVOPS_BRANCH_SETUP.md).

## Azure deployment

Reuse an approved Windows App Service plan at Standard tier or higher with capacity for production
and the `staging` slot. When a new plan is needed, the default is Windows Standard S1 with one
instance initially. Both slots share the plan.

IIS serves `index.html`, fingerprinted `assets/`, and the public `version.json` directly. Vite
copies `public/web.config` into `dist/` for IIS. Node.js and npm are development and CI tools. The
production app needs no Node.js runtime or startup command.

After the quality gates pass, a non-PR `dev` run packages the tested build as `app.zip` with
`index.html`, `assets/`, `version.json`, and `web.config` at the archive root. CI checks the ZIP
layout and publishes a separate SHA-256 provenance manifest. Release downloads and verifies the
original package by CI run ID, ZIP-deploys to `staging` with remote build and auto-swap disabled,
and explicitly swaps only after staging passes smoke checks. Production is then verified against the
same artifact identity.

Administrators keep the Azure target identifiers in a release-only Library variable group, authorize
the service connection, configure the protected environment and exclusive lock, and validate IIS and
the slot transaction in a non-production app. The release discovers the production and staging
default HTTPS origins from Azure, so their URLs do not need to be copied into pipeline
configuration. It also finds the registered CI definition by repository and YAML path.
[App Service setup](AZURE_APP_SERVICE_SETUP.md) · [Branch policies](AZURE_DEVOPS_BRANCH_SETUP.md) ·
[Release and rollback](docs/release-runbook.md)

## Troubleshooting

- **Engine warning:** install the `.nvmrc` Node version and use npm 12.2.x.
- **Playwright executable missing:** run `npx playwright install chromium`.
- **Hook did not install:** run `npm run prepare`; verify Git can execute `.husky/pre-commit` and
  `.husky/pre-push`.
- **Azure package not published:** only a fully successful, non-PR `refs/heads/dev` run is eligible.
- **Release pipeline fails immediately:** create and authorize `frontend-starter-release`, verify
  all required group values, and complete the administrator/environment checks before queuing it.

Architecture and operational decisions are documented in
[docs/architecture.md](docs/architecture.md).
