# Feature documentation

Developers and coding agents must document every new feature in the same
change as its implementation. Create one guide per feature under
`docs/features/` using a short lowercase name with hyphens. Link it from
this index and from the guide where a reader would look for it.

## Feature index

- [Existing site screens and example URLs](../../README.md#explore-the-site)
- [Route selections and defaults](../application/architecture.md#route-behavior)
- [HTTP errors and the standalone VPN notice](http-errors.md)
- [Adding files to the deployment ZIP](package-inputs.md)
- [Jinja formatting in VS Code and the terminal](jinja-formatting.md)
- [Approve a release and check both websites on the VPN](vpn-release-checks.md)
- [Basic Azure deployment](azure-deployment.md)
- [Diagnose Dev Build authorization failures](dev-build-diagnostics.md)
- [Diagnose staging and promotion failures](release-diagnostics.md)
- [Review pipeline access for ttk_contributor](pipeline-access.md)

## Write a feature guide

Copy this outline into the new file and replace the prompts. Keep the
example small enough for a teammate to try from a fresh checkout. Use
dummy data and leave out credentials and private records.

```markdown
# Feature name

Who uses this feature and what can they accomplish?

## How to use it

List prerequisites, then give a URL, command or short sequence of steps.
Show the expected result and explain relevant defaults or limits.

## What can go wrong

Describe an invalid input or common failure, the response and how to recover.

## How to verify it

Link to the relevant tests. Give a focused command and the expected outcome.
Include any browser or manual check that the automated tests cannot perform.

## Where to change it

Link to the main implementation files and any related setup or operations guide.
```

For example, a guide to chapter selection would explain that `/story`
opens chapter 1, `/story?chapter=2` displays “Video unavailable” and
`/story?chapter=` returns 404. It would link to the
[route](../../app/main/routes.py) and [site tests](../../tests/test_site.py)
and give the reader a command to verify chapter navigation.

```text
python -m pytest -q tests/test_site.py::test_chapter tests/test_site.py::test_companion
```

## Keep documentation current

Check documentation on **every change**, including fixes, refactors,
renames and removals. Update affected material in the same change.
If an existing feature has no guide, create one when changing its behavior.

- **Behavior or setup** — Update the feature guide, examples, defaults,
  [README](../../README.md), [architecture](../application/architecture.md)
  and [setup](../development/setup.md) wherever the facts changed.
- **Tests or tooling** — Update the [test guide](../development/testing.md)
  and [quality checks](../development/quality-checks.md) when commands,
  coverage expectations or responsibilities change.
- **Operations or workflow** — Update affected [runbooks](../operations/),
  [agent instructions](../agents/instructions.md), onboarding and team
  references. Preserve dated evidence as a historical record.
- **Renames or removals** — Fix incoming links, retire obsolete instructions
  and explain any replacement or migration readers need.

Before handoff, follow the links, try the documented example and check the
result against the implementation. Link the new or updated guides in the PR
or agent handoff and identify any checks or team updates still pending.
For a change that leaves all documentation accurate, briefly explain why
no edits were needed.
