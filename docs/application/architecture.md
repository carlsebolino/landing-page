# Application structure

The root entry point [`main.py`](../../main.py) calls
[`create_app()`](../../app/__init__.py) and exposes the Flask instance as `app`.
Running the file directly starts the local development server.
The factory loads [`Config`](../../config.py) and requires a nonblank string for
`APP_NAME`. Invalid configuration raises `ValueError` before the factory registers
the [`main` Blueprint](../../app/main/__init__.py).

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

## Media and packaging

[The video partial](../../app/templates/_vision_video.html) uses the same
MP4 on Home and chapter 1 with native controls and `preload="none"`.
Home uses the poster starting with `4d101655` and Story uses `a33530ea`.
[The stylesheet](../../app/static/css/site.css) loads four local WOFF2
faces from `../assets/fonts/`. The logo and posters use `/static/assets/images/`.
These URLs and `/static/assets/video/` rely on the host's access restrictions.

[Package inputs](../../scripts/package.py) come from the Git index and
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

`GET /healthz` reads the non-secret `build-id.txt` beside `main.py` and returns
the packaged build ID with caching disabled. A missing or invalid marker returns
503 by design in an unpackaged checkout. Slot probes require both the expected
root response and the pinned build ID. No route needs a database or login.

Keep related routes together. When a separate feature needs its own Blueprint,
create a sibling package under `app/` and register it in the factory.
