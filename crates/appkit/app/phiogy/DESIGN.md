# Phiogy - the one design

Every screen obeys this. No screen gets its own look, and no screen is
left on the old design. Phone and desktop are the SAME screen rows; they
differ only in how the renderer lays them out (column vs page), never in
content or look. This file is the single spec; a screen is "done" only
when it meets every line here and its test passes.

## The look

1. One light-blue theme, everywhere. No dark, no second palette, no
   per-screen colour. (`plain-blue-screens-on-a-path`)
2. No hard-coded colours. Every colour comes from the theme
   (`data/theme.tsv`), read by token - never a hex in code or data.
   (`no-hard-coded-colours`)
3. No solid fills and no grey meshes. A ground groups things; it does
   not decorate. One grid is one section under one bar, the section
   named once. (`collection-bar-and-sections`)
4. Items never touch. Every row, chip, tile and card keeps one gap from
   its neighbours, from the one gap token - never a bespoke margin.
   (`items-never-touch`)
5. Icons sit on grounds, on the font's own basis (pill and radii like
   the p mark). Never a borrowed icon set. (`icons-on-the-font-basis`)
6. Logos lowercase. UI copy uses a hyphen, never an em dash.
   (`logo-name-one-case`, `ui-copy-hyphen-not-em-dash`)

## The shape

7. One base. No `@desktop` / `@phone` screen overrides. If a screen
   needs to read differently on a wide window, that is the renderer's
   job (column vs page), not a second copy of the screen.
   (`one-app-many-configs`, the user, 7 Dec 2026: "same base and all")
8. Flows are full screens with a back, reached along a path. Never an
   overlay, never a tab strip standing in for navigation. Screens are
   built from `screen.tsv` by one component family. (`plain-blue`,
   `site-is-data`, `data-only-component-does-the-work`)
9. Three places to a row: start, middle, end; the middle is centred.
   (`layout-three-places`)

## The behaviour

10. Every action is a `PDeed(verb, value)` carried on the one bus and
    dispatched through `stage.act` to the content view's `tell()` /
    `act()`. No bespoke per-screen handler.
    (`one-way-to-handle-actions`)
11. Sign in is one field (a username OR an email) and a code. No tabs,
    no password field, ever. (`pmoji-and-phiogy-flows`)
12. Pmoji are our own emoji, drawn on the Phi font; the picker offers
    the host's packs. (`pmoji-and-phiogy-flows`)

## Not yet pinned (needs the canvas before it is applied)

- The Pmoji welcome / join / store screens, and the stream + view-all
  on them, were designed on a canvas and are NOT yet in `screen.tsv`.
  They will be landed from that canvas, not reinvented here.

## The order of the march

Base first, then the screens a new user meets, then the rest. Each is
brought to the spec and its test run before the next is touched.

1. Collapse the base: drop `welcome@desktop` and `phigals@desktop`.
2. welcome -> signin/code -> name/editname  (the way in)
3. home -> feed -> reels -> post -> compose  (the daily surface)
4. room -> direct -> inbox -> notices        (talk)
5. people -> profile -> hosts -> host        (who)
6. files -> saved -> preview                 (things)
7. builder -> phigal -> phigals -> surface -> layout -> edit  (make)
8. call -> waiting -> confirm                 (calls)
9. every `row:*` cell template, last, against the screens that use it
