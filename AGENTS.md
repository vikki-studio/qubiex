# TASK — Personal portfolio website, single self-contained file

## Goal
Write ONE file: `index.html` in the current directory. A complete, production-quality
personal portfolio website for a developer/creator who works under the brand
**Orinex.dev**.

## HARD RULES
1. **One self-contained file.** All CSS in a single inline `<style>` block, all JS in a
   single inline `<script>` block. No external stylesheet, no external JS, no CDN.
2. It must open by double-clicking and look complete with **zero network requests**.
   Exception: Google Fonts is allowed via `<link>` ONLY if you also provide a robust
   system-font fallback stack. Prefer pure system fonts to keep it fully offline.
3. No frameworks. No build step. Vanilla HTML/CSS/JS only.
4. No placeholder lorem ipsum text. Write real, specific copy (see CONTENT below).
5. Must be fully responsive: correct at 360px, 768px, 1280px, 1920px wide.

## DESIGN — Material UI style (non-negotiable, this is the owner's standing preference)
- **Solid flat colour fills only.** Absolutely no `linear-gradient`,
  `radial-gradient`, `conic-gradient` anywhere — not on buttons, cards, hero, text, or
  borders.
- **No glassmorphism, no backdrop-filter, no blur, no glow, no neon.**
- **Real 3D elevation shadows** are required — layered multi-stop box-shadows in the
  Material style, e.g.
  `box-shadow: 0 1px 2px rgba(0,0,0,.30), 0 2px 6px rgba(0,0,0,.22), 0 6px 16px rgba(0,0,0,.18);`
  Cards lift on hover (larger shadow + 2px translateY), transitions 180-220ms
  `cubic-bezier(.4,0,.2,1)`.
- Rounded corners: 8px on cards, 4px on buttons/inputs.
- Generous whitespace, a clear 8px spacing scale, max content width 1120px.
- Typography: strong hierarchy, large tight headings (letter-spacing -0.02em), body
  16px/1.65, muted secondary colour.

## PALETTE — dark theme, flat
```
--bg:        #0D1117   page background
--surface:   #161B22   card surface
--surface-2: #1C232C   raised surface / hover
--border:    #2A323D   hairline borders
--text:      #E6EDF3   primary text
--text-dim:  #8B949E   secondary text
--accent:    #4C8DFF   primary accent (buttons, links, highlights)
--accent-2:  #E0A030   secondary accent (used sparingly, for tags/badges)
--ok:        #3FB950   success dots
```
Use these exact hexes. Flat fills only.

## CONTENT — write this real copy

**Brand:** Orinex.dev — handled by "The Ghost".
**Positioning line:** "I build things that ship — apps, automation, and video."

**Hero**
- H1: `Orinex.dev`
- Sub: `Full-stack builds, WhatsApp automation, and code-generated video.`
- Two buttons: `See the work` (primary, scrolls to work) and `Get in touch`
  (secondary, scrolls to contact).

**About** (2 short paragraphs, first person, confident, no fluff)
- Talks about building full-stack products with TypeScript and PostgreSQL, wiring
  WhatsApp Business API automation for small businesses, and producing video and 3D
  entirely from code (no asset pipelines, no stock footage).
- Mentions shipping fast, keeping things simple, and preferring the boring reliable
  solution.

**Work — 4 project cards.** Each card: title, one-line description, a tag row, and a
small "View details" link that opens a modal (see below).
1. **WhatsApp CRM** — `TypeScript · PostgreSQL · Meta Cloud API`
   "A CRM for local businesses. Lead capture, template messaging, and conversation
   history in one place."
2. **Code-Generated Video Pipeline** — `HTML · CSS · GSAP · FFmpeg`
   "Narrated explainer videos rendered straight from code. Captions, motion, and timing
   are all deterministic."
3. **3D Characters in Pure CSS** — `CSS 3D · Vanilla JS`
   "Faceted characters built from divs and clip-paths. No WebGL, no model files, about
   1,200 faces."
4. **Automation Workflows** — `n8n · Node.js · Webhooks`
   "Event-driven jobs that move data between tools without anyone copying and pasting."

Each card needs a flat solid colour thumbnail block (no image files) — use a flat
`--surface-2` panel with a simple geometric CSS shape inside (a square, circle, or
triangle made with `clip-path`) in `--accent`. No gradients, no images.

**Skills row** — flat pill badges: TypeScript, Node.js, PostgreSQL, React, Python,
Meta WhatsApp API, FFmpeg, n8n, CSS 3D, Docker.

**Contact**
- Line: `Got something to build?`
- Email button: `hello@orinex.dev`
- Three flat social buttons: GitHub, Telegram, X — text labels only, no external icons
  or images. `href="#"` is fine.

**Footer** — `© 2026 Orinex.dev · Built by hand, in code.`

## INTERACTION (vanilla JS, must all work)
1. **Sticky header** that gains a solid `--surface` background and a bottom border once
   the page is scrolled more than 40px.
2. **Smooth scroll** for nav links and the hero buttons (`scroll-behavior: smooth`
   plus `scroll-margin-top` so the sticky header does not cover the section heading).
3. **Project modal**: clicking "View details" opens an overlay with the project title,
   a longer 3-sentence description, and the full tag list. Close via the X button, the
   backdrop, or the Escape key. Trap focus inside the modal while open and restore it
   on close. Prevent body scroll while open.
4. **Scroll reveal**: sections fade up 12px and become fully opaque via
   `IntersectionObserver`. Must degrade gracefully (content visible if JS fails) —
   use a `.js` class on `<html>` set by script so no-JS users still see everything.
5. **Active nav link** highlighting based on which section is in view.

## ACCESSIBILITY
- Every interactive element reachable by keyboard, visible `:focus-visible` outline in
  `--accent`.
- `aria-label` on icon-only buttons, `aria-modal="true"` and `role="dialog"` on the
  modal, `alt`/`aria-hidden` handled correctly.
- Respect `prefers-reduced-motion: reduce` — disable transitions and reveal animation.
- Semantic landmarks: `header`, `nav`, `main`, `section`, `footer`.
- Colour contrast meets WCAG AA against the dark background.

## QUALITY BAR
- Zero console errors.
- No horizontal scrollbar at any width from 360px to 1920px.
- No element overlaps or clipping at any breakpoint.
- Every link and button has a visible hover and focus state.
- The page must look finished, not like a template — real spacing, real hierarchy.
- No `TODO`, no placeholder text anywhere in the output.

## DELIVERABLE
Write exactly one file `index.html` in the current directory. When done, print the
single line: `BUILD_DONE index.html portfolio`
