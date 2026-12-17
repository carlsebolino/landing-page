# HTTP errors and the VPN notice

Visitors get a recovery link when Flask cannot serve a page. A 403 response
directs them to connect to the **Managed-Bjerringbro VPN** and reload.

## How to use it

Run [Flask locally](../development/setup.md) and visit
[/story?chapter=0](http://127.0.0.1:5173/story?chapter=0) for a 404.
The [standalone preview](http://127.0.0.1:5173/static/403.html) returns 200 as
a normal file. When Flask raises 403, it returns the same HTML with status
403 Forbidden. This adds no login or VPN check.

For [Azure App Service Error Pages](https://learn.microsoft.com/en-us/azure/app-service/configure-error-pages),
an authorized operator can open **Settings → Configuration → Error pages** on
a Premium plan. Upload [403.html](../../app/static/403.html) under **403 Access
restrictions** and apply the change. The HTML includes its own CSS and
illustration. Keep the file under 10 KB.

Only the 403 page requests [Grundfos TheSans Bold](https://cdn.grundfos.com/fonts/GrundfosTheSans-Bold.woff2)
from the CDN. The heading, label, bold text and link use weight 700.
The browser displays an installed font or Arial while the font loads and
keeps the fallback if the request fails. The main site still uses local fonts.

## What can go wrong

Requests blocked by Azure never reach Flask. Deploying the ZIP alone cannot
customize those responses. Azure’s **Apply to all requests** option also
overrides application 403 responses. Leave it off to target only front-end
failures. A 401 uses the sign-in message and preserves the authentication
challenge when Flask handles it.

## How to verify it

Run `python -m pytest -q tests/test_app.py tests/test_site.py` to check
[health JSON](../../tests/test_app.py), [status codes, headers and safe
messages](../../tests/test_site.py). Check desktop and mobile widths. Follow
**Return home** and confirm Home opens. Open the HTML offline to check the
inline styles and lock illustration. On a restricted network before connecting
to the VPN, the Azure operator should verify that the font loads in the
browser without cross-origin or content security policy errors. Block the font
request and reload to confirm that the VPN instructions remain readable.

## Where to change it

The [errors Blueprint](../../app/errors/__init__.py) registers an app-wide
HTTP exception handler. Edit [403.html](../../app/static/403.html) and have
the Azure operator upload the updated file. Other errors use
[error.html](../../app/templates/error.html) and [site.css](../../app/static/css/site.css).
See the [application structure](../application/architecture.md#route-behavior).
