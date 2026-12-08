# Dependency and security policy

CI runs `npm audit --audit-level=high` against the committed lockfile and fails for high or critical
findings. It never runs `npm audit fix` or performs automatic upgrades. Dependabot or equivalent may
be configured separately, but every update still requires the normal review and test path.

## Current time-bounded exception

Reviewed 2026-12-08; review or remove by **2027-01-08**.

| Advisory                                     | Path                                  | Severity | Exposure and control                                                                                                                                                                                                                                                                                                | Owner               |
| -------------------------------------------- | ------------------------------------- | -------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------- |
| `GHSA-g3hv-75wg-m249`, `GHSA-c859-jr93-m5j4` | `archiver > readdir-glob > minimatch` | Moderate | `archiver` runs only in trusted post-test CI and receives the fixed local `dist/` path, never a user-supplied glob or runtime request. Release agents do not install or execute it. npm currently offers only a forced breaking downgrade, so maintainers must monitor for a compatible patched transitive release. | Starter maintainers |

These three reported vulnerable package instances are below the enforced high-severity threshold;
the entry is still explicit because the lockfile retains them. Reassess immediately if packaging
inputs become untrusted, an exploit path is demonstrated, severity increases, or a compatible fix
ships.

Any future exception must record the advisory ID, affected package/path, exploitability in this
static build context, compensating controls, owner, approval, and an explicit review/expiry date. Do
not add audit ignores or lower the severity gate simply to make CI pass.

The IIS CSP and related headers are defense in depth. Before production activation, verify actual
responses, TLS/HTTPS-only behavior, redirect behavior, App Service Authentication/access policy,
deployment service-connection scope, environment checks, logging retention, and that smoke
credentials cannot reach untrusted PR jobs.
