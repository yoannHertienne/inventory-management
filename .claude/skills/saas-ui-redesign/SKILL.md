---
name: saas-ui-redesign
description: Redesign a Vue 3 application's UI into a modern SaaS-style interface with a vertical sidebar navigation on the left instead of a top nav bar, consistent spacing, shared design tokens and a polished professional look. Use this skill whenever the user asks to redesign, modernize, restyle, polish or "make professional" a Vue app's UI, wants a left sidebar or vertical navigation, wants to replace a top navbar or header tabs, or complains about inconsistent spacing or an amateur look, even if they never say "SaaS" or "sidebar".
---

# SaaS UI redesign for Vue 3

Turn a Vue 3 app into a modern SaaS-style interface: a left sidebar for navigation, one spacing scale, shared tokens, and views that all look like they belong to the same product.

The redesign is a change of presentation only. Routes, filters, API calls and data logic must come out exactly as they went in. That constraint is what makes the work safe to review: a reader should be able to look at the diff and see only template structure and styles.

## Bundled files

- `assets/tokens.css`: design tokens only (color, spacing, radius, shadow, type, sidebar sizes, mobile bar height) in a `:root` block. Safe to add to any app.
- `assets/base.css`: optional shared `body`, `.page`, `.page-header`, `.card` rules. Merge these by hand: apps usually already define global `body` and `.card` rules, and pasting these blindly collides with them.
- `assets/AppSidebar.vue`: collapsible sidebar with a mobile drawer, inline SVG icons, accessible active state. A template to adapt, not to import as-is.
- `references/checklist.md`: the final review list. Read it before declaring the work done.

## Workflow

### 1. Audit before touching anything

Read `App.vue` (or the root layout), the router config, `main.js`, and skim two or three views and one modal. Note:

- Where the navigation lives and what it contains (routes, language switcher, profile menu, other header widgets). Every widget in the old header needs a new home; losing one silently is the most common regression.
- Whether the app has an existing palette or design system (CLAUDE.md, a global stylesheet, repeated hex values). Keep its hues and map them onto the token names rather than inventing a new brand.
- Which UI libraries are installed. Use them if present. Do not add dependencies; icons are inline SVG.
- How i18n is wired, if at all, so nav labels keep going through it.

If the project's CLAUDE.md assigns `.vue` work to a specific subagent (for example a `vue-expert`), follow that. Creating or heavily editing `.vue` files is exactly the work it covers.

### 2. Establish tokens

Add `assets/tokens.css` to the app (a new `tokens.css` imported from `main.js` is simplest). Adjust colors to the app's palette. Then merge `assets/base.css` into the existing global styles, keeping whichever existing `body` and `.card` rules the app already has and only adding what is missing. Everything after this step references tokens; that is what makes spacing consistent rather than approximately consistent.

### 3. Build the shell

Copy `assets/AppSidebar.vue` into `src/components/`, replace its `navItems` with the app's routes, route labels through i18n if the app uses it, and put the old header's extra widgets in the `footer` slot (profile, language). Then restructure `App.vue`:

- Remove the top nav markup and its CSS, including any `padding-top`/`margin-top` that compensated for a fixed header.
- Wrap in `.app-shell` (flex), with `<AppSidebar>` and a `<main>` content area whose left offset follows the sidebar width, collapsed or not. The component's header comment shows the contract.
- Responsive behavior is built into the template and worth keeping: 1024px and up the sidebar is expanded, 768 to 1023px it starts as an icons-only rail (an expanded sidebar there would eat a third of the screen), and below 768px it is a drawer (even a rail is too wide on a phone). A manual toggle always wins over the automatic default and is remembered. On a tablet, expanding the sidebar overlays the content instead of pushing it, so the parent's content margin must not follow `collapsed` in that range; the header comment has the CSS.
- Keep `<router-view />` inside `<main>`, which is the single scroll container for content.

### 4. Normalize the views

For each view and modal, in this order, so diffs stay reviewable:

1. Wrap content in `.page` with a `.page-header` (title left, actions/filters right).
2. Replace ad-hoc cards with `.card` or token-based equivalents.
3. Replace hard-coded padding, margin, gap, radius, shadow and colors with tokens. Odd values like 13px or 22px are the visible symptom of inconsistent spacing, so search for them.
4. Align tables, inputs, buttons, chips and modals to one look across views.
5. Make sure hover, focus-visible, disabled, loading and empty states exist.

Large views (over ~500 lines) are better handled one at a time, each followed by a quick render check, than in one sweep. Don't restructure data logic, rename props, or "clean up" scripts along the way; it hides the real change.

### 5. Verify in a browser

Start the app and check every route at about 1440px, 1024px and 390px wide. If Playwright tools are available, use them for screenshots and console messages. Look for: horizontal page scroll, content hidden under the sidebar, a wrong active nav item on direct load, broken drawer at mobile width, console errors. Fix what you find, then run the app's production build (for example `npm run build`; it catches template and import mistakes that a dev server tolerates) and walk through `references/checklist.md`.

If the user kept a top nav (or any other fixed-width element) that makes pages scroll sideways on narrow screens, do not leave it silently. It sits outside what they asked you to change, but they will hit it the first time they open the app on a phone. Say so in the report with the measured overflow and offer the smallest fix (for example letting the nav scroll horizontally or collapse to a menu button).

### 6. Report

Summarize in a few lines: what the shell looks like, which views were normalized, anything deliberately left alone (and why), and anything that needs the user's eye. Include a before/after screenshot of at least the main view when you can.

## Defaults and judgment calls

- Sidebar is dark on a light page; the content area stays light. If the app is already dark-themed, mirror that instead.
- Dark mode, new fonts and new icon libraries are out of scope unless asked for. They multiply the review surface without being what the user asked for.
- If the user asked only for spacing and polish and wants to keep the top nav, skip step 3 and do steps 1, 2, 4, 5.
- The repo may be public: do not commit credentials, internal hostnames or private registry URLs while doing this work.
