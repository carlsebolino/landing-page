# Architecture decisions

## Static application boundary

The starter serves one static HTML page and a stylesheet. The TypeScript entry imports the
stylesheet. Teams add modules as their approved requirements call for them. For restricted access,
configure approved Azure App Service Authentication at the hosting layer.

## User interface and accessibility

HTML provides the document language, main landmark, and heading. CSS provides a readable layout at
narrow widths and a focus style for controls that teams add later.

Playwright and axe-core check the production page over HTTP. Vitest exercises pipeline helpers and
supports future application unit tests. The baseline has no application logic requiring unit tests.

## Build and Windows App Service hosting

Vite emits static files only. Its build plugin adds a public version marker containing source
commit, CI run, and build time supplied by Azure predefined variables; local builds use explicit
local values. No secret or environment-specific application configuration is compiled in.

`public/web.config` is copied to the ZIP root. IIS serves `index.html`, JSON, SVG, and fingerprinted
assets directly. It sets security headers and requires revalidation of cached static responses so
the HTML and version marker refresh after a swap. The site uses direct file URLs and missing assets
return 404. Vite preview also uses direct file URLs. Verify the headers and caching through the
actual App Service endpoint, including any authentication or proxy layer.

Preferred hosting is an approved existing Windows Standard-or-higher plan with sufficient capacity.
The new-plan default is Windows Standard S1 with one instance, shared by production and staging.
Release uses ZIP extraction on both slots. App Service runs IIS and serves the extracted files.

Linux App Service is not supported by this initial decision. Adopting it requires a documented,
pinned production static server or approved container; Vite preview is never a production server.

## Build-once release architecture

The CI and release trust boundaries are separate:

1. Required CI installs from the lockfile and runs formatting, lint, strict types, unit/coverage,
   production build, Playwright/axe, and high-severity audit gates.
2. Only a successful non-PR `dev` run archives the tested `dist/`. CI checks that the ZIP entries
   match the build layout and include the generated stylesheet in `assets/`. Smoke checks verify the
   HTML landmark and title, referenced static assets, and deployed version.
3. A separate manifest records repository, source ref/commit/tree, definition/run, timestamp,
   artifact name, and the final ZIP SHA-256.
4. Main PR validation allows only `dev`, requires proposed-tree equality, resolves an exact eligible
   dev run, downloads its artifact, and checks manifest/digest.
5. After a protected two-parent merge, release resolves the registered CI definition by repository
   and YAML path. It repeats PR/tree/run/digest checks and downloads the original ZIP by explicit
   run ID.
6. An Azure environment exclusive lock covers staging deployment, readiness/identity checks, the
   final stale-run check, one explicit swap, production verification, and any verified swap-back.

The release scripts use only Node built-ins so the release agent needs no `npm install`. Network and
Azure task behavior must be exercised in a non-production environment before production
authorization.
