# Redesign checklist

Use this at the end of the redesign. Each item exists because it is where redesigns most often look "almost right but off".

## Shell
- [ ] The old top nav is gone, not just hidden. No leftover `padding-top` or `margin-top` compensating for a fixed header.
- [ ] Exactly one scroll container for page content. The sidebar stays fixed while content scrolls.
- [ ] Active nav item is correct on direct load of every route and on nested routes (use `route.path.startsWith`, with `/` matched exactly).
- [ ] Collapsed state survives reload, and the app still works if `localStorage` throws.
- [ ] Below 768px the sidebar becomes a drawer: opens from a menu button, closes on route change, on overlay click and on Escape.

## Spacing and layout
- [ ] No hard-coded spacing values outside the token scale (`grep -nE "padding|margin|gap" ` and scan for odd numbers).
- [ ] Every view starts with the same page header (title left, actions right) and the same outer padding.
- [ ] Cards share one radius, border and shadow. No view defines its own card look.
- [ ] Grids use `gap`, not margins on children.

## Components and states
- [ ] Buttons, inputs, selects, chips and tables look the same in every view and every modal.
- [ ] Modals use the token radius/shadow and a consistent overlay.
- [ ] Hover, focus-visible, disabled, loading and empty states exist for interactive elements and data blocks.
- [ ] Status colors come from the status tokens only.

## Accessibility and polish
- [ ] Nav is a `<nav aria-label>` containing a list of links, with `aria-current="page"` on the active one.
- [ ] Collapsed icon-only items keep an accessible name (`aria-label` or visible-on-hover tooltip).
- [ ] Text contrast is at least 4.5:1 on the dark sidebar and on muted text.
- [ ] Keyboard: Tab reaches every nav item, focus ring is visible.

## Behavior preserved
- [ ] Routes, filters, API calls and data logic are unchanged (`git diff` shows only template structure and styles in views).
- [ ] No new runtime dependencies in `package.json`.
- [ ] No console errors on any route.
- [ ] Screenshots taken at ~1440px, ~1024px and ~390px for every route, and none show horizontal page scroll.
