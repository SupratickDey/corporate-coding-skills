---
name: ccs-html-css
description: HTML and CSS standard - semantic markup, WCAG 2.2 AA, forms, responsive layout, design tokens. Use when writing markup or styles.
---

# HTML and CSS Standard

Semantic, accessible, responsive and maintainable markup and styles. Most accessibility is won or lost in HTML.

## When to use

- Writing or reviewing HTML, templates, CSS, design tokens or email HTML.
- Accessibility (WCAG 2.2 AA), responsive layout, page performance and SEO metadata work.

## HTML

### Document basics
```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Specific page title - Product</title>
  <meta name="description" content="One sentence describing the page.">
  <link rel="icon" href="/favicon.svg" type="image/svg+xml">
</head>
<body>
  <a class="skip-link" href="#main">Skip to content</a>
  <header>...</header>
  <nav aria-label="Primary">...</nav>
  <main id="main">...</main>
  <footer>...</footer>
</body>
</html>
```

### Semantics
- Use elements for their meaning: `header`, `nav`, `main` (one per page), `section` (with a heading), `article`, `aside`, `footer`, `figure`/`figcaption`, `time`, `address`.
- Headings form an outline: one `h1`, no skipped levels. Do not pick headings for size; style with CSS.
- `button` for actions, `a href` for navigation. Never `div`/`span` with click handlers.
- Lists for lists (`ul`, `ol`, `dl`); tables for tabular data only, with `caption`, `th`, and `scope`.
- `img` always has `alt` (descriptive, or empty for decorative); include `width` and `height` to prevent layout shift; `loading="lazy"` below the fold.
- Valid, well-nested markup; check with the W3C validator or `html-validate`.

### Forms
- Every control has a visible `<label for>`; placeholders are not labels.
- Use correct input types and attributes: `type="email"`, `inputmode`, `autocomplete="email"`, `required`, `minlength`, `pattern` as UX helpers (server validates again).
- Group related controls with `fieldset` and `legend`.
- Errors: text next to the field, associated with `aria-describedby`, `aria-invalid="true"`; do not rely on colour only.
- Buttons have explicit `type` (`submit`, `button`).

### ARIA
- First rule of ARIA: do not use ARIA if a native element does the job.
- When building custom widgets (tabs, combobox, dialog), follow the WAI-ARIA Authoring Practices patterns exactly, including keyboard behaviour, or use a vetted library.
- Use `<dialog>` for modals: `showModal()` makes the rest of the page inert and Esc closes it (browser-provided); put `autofocus` on the best initial focus target (the close button if nothing needs input first) and test that focus returns to the opener on close.
- Live regions (`aria-live="polite"`, `role="status"`, `role="alert"`) for dynamic messages.

## Accessibility essentials (WCAG 2.2 AA)

- Text contrast at least 4.5:1 (3:1 for large text and UI components).
- Visible focus indicator on every focusable element (`:focus-visible`), never `outline: none` without a replacement.
- Keyboard: everything operable, logical tab order, no traps.
- Target size at least 24 by 24 CSS pixels (2.5.8).
- New in 2.2 at AA: focused elements are not fully hidden by sticky headers or banners (2.4.11, use `scroll-padding`/`scroll-margin`); every drag interaction has a pointer alternative (2.5.7); login does not require a cognitive test, so allow paste and password managers (3.3.8). At level A: where help is offered on several pages it stays in the same relative place (3.2.6), and information already entered is not asked for again (3.3.7). Criterion 4.1.1 Parsing is obsolete in 2.2.
- Content reflows at 320 CSS px width and 400% zoom without horizontal scroll (except data tables, maps).
- Respect `prefers-reduced-motion`; no moving, blinking or scrolling content that starts automatically and lasts over 5 seconds without a pause control, and a way to pause or stop auto-updating content (2.2.2).
- Language set on `html` and on passages in other languages.
- Test: axe or Lighthouse, keyboard-only pass, screen reader smoke test.

## CSS architecture

- Choose one approach per project and stick to it:
  - **Utility-first** (Tailwind CSS v4 targets Safari 16.4+, Chrome 111+, Firefox 128+; configure in CSS with `@import "tailwindcss"` and an `@theme` block, and add `@reference` in component-scoped styles that use `@apply`): configure the theme with design tokens; extract components rather than repeating long class lists; use `@apply` sparingly.
  - **CSS Modules** or scoped styles in component frameworks.
  - **BEM** (`block__element--modifier`) for global CSS or server-rendered templates.
- **Design tokens** as CSS custom properties: colours, spacing scale, typography scale, radii, shadows, z-index layers, breakpoints.

```css
:root {
  --color-text: #1a1a1a;
  --color-bg: #ffffff;
  --color-primary: #0b57d0;
  --space-1: 0.25rem;
  --space-2: 0.5rem;
  --space-4: 1rem;
  --radius-md: 0.5rem;
  --font-body: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
}
@media (prefers-color-scheme: dark) {
  :root { --color-text: #f2f2f2; --color-bg: #121212; }
}
```

- No magic numbers: use tokens.
- Keep specificity low and flat: classes, not IDs, for styling; avoid nesting deeper than three levels; no `!important` except for utilities or overriding third-party styles, with a comment. Use cascade layers (`@layer reset, base, components, utilities`) to control order.
- Units: `rem` for type and spacing, `%`/`fr`/viewport units for layout, `px` for hairlines. Use `clamp()` for fluid type.
- Logical properties (`margin-inline`, `padding-block`) to support RTL languages.

## Layout and responsiveness

- Mobile-first: base styles for small screens; `min-width` media queries to enhance.
- Flexbox for one-dimensional layout, Grid for two-dimensional; avoid floats and absolute positioning for layout.
- Container queries (`@container`) for components that adapt to their container.
- Use `gap` instead of margins between flex/grid children.
- Fluid images: `max-width: 100%; height: auto;`.
- Test at common breakpoints and in between; test zoom and text-size increases.

## Modern CSS to prefer

`:is()`, `:where()` (zero specificity), `:has()`, nesting (native), `aspect-ratio`, `clamp()`, custom properties, `@container`, `@layer`, `color-mix()`, `inset`, `scroll-margin`, `prefers-*` media features. MDN shows Baseline widely available for `:has()` (since 2023-12), `@container` (2023-02), `@layer` (2022-03), `color-mix()` (2023-05) and `<dialog>` (2022-03). Check every other feature against the project browser matrix (Browserslist) and use Autoprefixer/Lightning CSS.

## Performance

- Inline critical CSS for above-the-fold content on content sites; load the rest asynchronously.
- Remove unused CSS (Tailwind JIT, PurgeCSS).
- Avoid expensive selectors and layout thrashing animations; animate `transform` and `opacity` only.
- `font-display: swap`; preload critical fonts; subset fonts; prefer system fonts.
- Responsive images with `srcset`/`sizes` or `<picture>` with AVIF/WebP.

## SEO and sharing

- Unique `title` and `meta description` per page; canonical URLs; Open Graph and Twitter card tags; structured data (JSON-LD) where relevant; `robots` rules for non-public pages; sitemaps.

## Email HTML

Table-based layout, inline styles (use a tool such as MJML), alt text on all images, a plain-text alternative, and testing across clients.

## Tooling

- Stylelint (standard config plus order plugin), Prettier, `html-validate`, axe in CI.

## Review checklist

- [ ] Semantic elements, one `h1`, logical heading order, valid markup.
- [ ] Forms labelled with accessible error messages.
- [ ] Keyboard and focus visible; contrast meets AA; reduced motion respected.
- [ ] Tokens used; low specificity; no unexplained `!important`.
- [ ] Responsive from 320 px; images sized and optimised.
- [ ] Stylelint and accessibility checks pass.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "A div with onClick is quicker." | It is invisible to keyboards and screen readers. Use a button. |
| "Remove the focus outline, it looks ugly." | Keyboard users cannot see where they are. Style `:focus-visible` instead. |
| "`!important` fixes it." | It starts a specificity war. Fix the cascade with layers or lower specificity. |
| "We only support desktop." | Users zoom, resize and use laptops with small screens. Build responsive by default. |
