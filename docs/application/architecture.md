# Application structure

The root entry point [`main.py`](../../main.py) calls
[`create_app()`](../../app/__init__.py) and exposes the Flask instance as `app`.
Running the file directly starts the local development server.
The factory loads [`Config`](../../config.py) and requires a nonblank string for
`APP_NAME`. Invalid configuration raises `ValueError` before the factory registers
the [`main` Blueprint](../../app/main/__init__.py) and
the [`errors` Blueprint](../../app/errors/__init__.py).

The Blueprint imports [its routes](../../app/main/routes.py) after creating `bp`.
`main.index` renders [Home](../../app/templates/home.html) with shared
[content](../../app/main/content.py). The base template uses `APP_NAME` as the
document title. Flask serves the stylesheet, fonts, images and video under
`/static/`. All five pages share the header and use regular links.
The [shared script](../../app/static/js/site.js) updates the selected panel
in place and follows browser history. Without JavaScript the links render
the same selections on the server. Home needs no JavaScript. The four
companion pages load the script once with `defer`. Story, Voices and Progress
fetch the selected HTML and replace the changing panel. Contribute changes
the active choice locally so the shared fields keep their values.

## Required folder structure

Developers and coding agents must follow these paths for every addition,
move and rename. Use the exact spelling and case shown in the
[project map](https://chatgpt.com/space/page_a1a48bd7682081918123c10e9c05b2f1).
Keep one authoritative copy of each source file. Extend the existing
feature or module when it already owns the behavior.

| File or responsibility | Required location |
| --- | --- |
| Entry point, settings and application factory | Keep `main.py` and `config.py` at the root. Keep the single factory in `app/__init__.py`. |
| Routes and shared content for the five screens | Use `app/main/routes.py` and `app/main/content.py`. A separate Blueprint belongs in a sibling Python package under `app/`. Register it in the factory. |
| Jinja pages and partials | Use `app/templates/`. Prefix shared partials with `_`. |
| Standalone VPN notice | Keep [403.html](../../app/static/403.html) in `app/static/` with its CSS and artwork inline. Use this same file for Azure App Service. |
| Styles, scripts and media | Use `app/static/css/`, `app/static/js/` and the `fonts/`, `images/` or `video/` folders under `app/static/assets/`. |
| Automated tests | Use `tests/test_<name>.py` at the repository root. Extend the relevant module when possible. |
| Checks, packaging and release tools | Put Python tooling in `scripts/`, Git hook entry points in `.githooks/` and Azure YAML definitions and templates in `pipelines/`. |
| Dependencies and tooling settings | Keep `requirements.txt`, `requirements-dev.txt`, `pyproject.toml` and `audit-exceptions.json` at the root. Use `locks/` for platform locks and `.vscode/` for shared editor settings. |
| Feature guides | Use `docs/features/<feature-name>.md` and the [feature index](../features/README.md). |
| Other documentation | Use `docs/application/`, `docs/development/`, `docs/operations/` or `docs/agents/` by audience. Keep `docs/maintainers.md` and the root `README.md` and `AGENTS.md` as entry points. |
| Generated files | Use ignored `build/` for local reports and rehearsal artifacts. Leave tool-managed files such as `.coverage`, `coverage.xml`, caches and `.venv/` in their configured locations. Keep them out of Git. |

Do not add loose source files at the root, duplicate the layout under a
second tree, nest `tests/` inside `app/` or `scripts/`, or copy design exports
into the application. For example, a new Story partial belongs at
`app/templates/_story_card.html`, its tests in `tests/test_site.py` and
its feature guide under `docs/features/`.

### Check paths before handoff

1. Compare proposed paths with the table and the current checkout. If a
   file has no defined home, describe the proposed location and reason
   for maintainer review before introducing a new convention. Only change
   the layout when the task explicitly calls for it. Leave unrelated
   misplaced files untouched and report them.
2. From the repository root, inspect the working tree, index and any
   untracked files. Review the PR's changed files too, since a clean
   working tree can still contain a misplaced committed file.

   ```text
   git status --short --untracked-files=all
   git diff --name-status
   git diff --cached --name-status
   ```

3. Fix misplaced files introduced by your change before handoff. For
   intentional moves, update imports, template references, asset URLs,
   tests, automation and documentation in the same change. Update the
   [project map](../../AGENTS.md#project-map) and this table when the layout changes.
4. For added or renamed templates and static files, check `application_files()` in
   [package.py](../../scripts/package.py) and run the
   [package tests](../../tests/test_package.py). A file in the right folder
   can still fail packaging if it is missing from the reviewed inputs.
   Have a [maintainer](../operations/branch-governance.md#sensitive-file-ownership)
   review changes to validation scripts and paths.

## Media and packaging

[The video partial](../../app/templates/_vision_video.html) uses the same
MP4 on Home and chapter 1 with native controls and `preload="none"`.
Home uses the poster starting with `4d101655` and Story uses `a33530ea`.
[The stylesheet](../../app/static/css/site.css) loads four local WOFF2
faces from `../assets/fonts/`. The logo and posters use `/static/assets/images/`.
These URLs and `/static/assets/video/` rely on the host's access restrictions.

[Package inputs](../features/package-inputs.md) come from the Git index and
matching regular files. Include the templates, script and media under
`app/` in the reviewed revision. The original export is unnecessary at runtime.

## Route behavior

| Route | Selection parameter | Values in display order |
| --- | --- | --- |
| `/story` | `chapter` | `1`, `2`, `3`, `4` |
| `/voices` | `domain` | `finance`, `manufacturing`, `customer`, `lab-verification` |
| `/progress` | `view` | `workstreams`, `pipeline` |
| `/contribute` | `type` | `idea`, `pov`, `suggestion` |

Omitting the parameter selects the first value. Empty, repeated and unknown
selections return 404. Only chapter 1 has a video. The interviews are pending
and Progress uses sample data. Contribution types share the same four fields.
The preview has no submit action, storage or POST endpoint.

The [HTTP error handler](../features/http-errors.md) applies across Blueprints,
including routing errors. Flask serves the standalone VPN notice for 403 and
uses the shared layout for other HTTP exceptions. Explicit health responses
keep their JSON body and cache policy.

`GET /healthz` reads the non-secret `build-id.txt` beside `main.py` and returns
the packaged build ID with caching disabled. A missing or invalid marker returns
503 by design in an unpackaged checkout. Slot probes require both the expected
root response and the pinned build ID. No route needs a database or login.

Keep related routes together. When a separate feature needs its own Blueprint,
create a sibling package under `app/` and register it in the factory.
