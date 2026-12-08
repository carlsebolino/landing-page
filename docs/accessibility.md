# Accessibility verification

The target is WCAG 2.2 AA where applicable. Automated checks cover machine-detectable failures.
Manual and assistive-technology review is also required.

## Automated checks

- `npm run test:e2e` runs axe-core against the production starter page.
- Browser tests check the heading, main landmark, stylesheet load, and narrow-viewport layout.

## Manual checklist before release

- At 200% zoom and at a 320 CSS-pixel viewport, check that text remains readable without horizontal
  scrolling.
- In forced-colors mode, check that text remains visible and readable.
- Use a screen reader to confirm the page title, main landmark, and heading.
- When a feature adds controls, verify keyboard operation, visible focus, accessible names, and
  contrast. Check reduced-motion preferences when adding motion.

Record the reviewer, browser and assistive technology, date, findings, and fixes in release
evidence.
