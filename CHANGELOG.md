# Changelog

## Unreleased

- `space-0-5` (2px) and `space-1-5` (6px) join the spacing scale. Consumers already drew both, through
  sixteen `spacing` recipes that only restated scale steps. Fifteen of those recipes are gone, and
  each caller writes the same values from the tokens: `outline-row`, `compact`, `compact-row`,
  `control-row`, `control-inset`, `field-heading`, `field-control`, `compact-break`, `inline-mark`,
  `search-hit-gap`, `compact-status`, `nested-search-hit`, `search-chip`, `occurrence-action-inset`
  and `resource-card-inset`. `compact-cell` remains.
- `patterns.viewport-fit` keeps an overlay inside the viewport. A dialog leaves 16px on each side, or
  8px in a viewport at most 600px wide, and a menu or small popover leaves 8px. `dialog.css` includes
  it as a `max-width`, so a host sets only the dialog's own width.
- `spacing.$tree-indent` (16px) and `spacing.$tree-indent-wide` (24px) are the two indents of a tree.
  The term picker's tree moves from `0.9rem` a level to the first, so it no longer follows the
  embedding page's root font size.
- `layer-sticky-raised` (11) is the position one above the sticky layer, which three consumers each
  calculated.
- `controls.focus-ring` takes `$inset: true` for a ring drawn inside its element.
- `authoring` gains `dialog`, `dialog-heading`, `dialog-button`, `dialog-primary`, `identity`,
  `field-error` and `settings-grid`, which the designer and the value constraint designer each
  defined for themselves.
- `patterns.field-error` writes one `color` in place of two, and takes `$color` for a component whose
  host can override it.
- `tokens.$material-type-levels` holds the size and weight of each Material M2 type level.
- `spacing` names seven more measurements: `$native-choice-size`, `$text-icon-size`,
  `$control-icon-offset`, `$occurrence-chip-height`, `$occurrence-row-overlap`,
  `$element-heading-height` and `$designer-icon-cell-width`, with the recipe `page-action-icon-inset`.
- The adoption check reports the mixins, functions, spacing recipes and spacing variables that
  exactly one consumer reads. The report is advisory and never fails `--strict`.
- The layout checks take a text box's padding off its width once. Chromium and Firefox leave the
  padding out of a text box's `clientWidth`, and the check subtracted it again, so a placeholder or
  a read-only value that fitted could be reported as cut off.
- `authoring.settings-dialog` releases the pinned header in a window no taller than 360px. The
  short-window rule came before the header's `position: sticky` at the same specificity, so the
  header stayed pinned at 400% zoom.
- `spacing` no longer holds `$designer-library-badge-size`, `$designer-drag-indicator-size` and
  `$designer-divider-grip-height`. The Library Sidebar stopped listing the template's own fields, and
  nothing else used them.
- Every recipe in `patterns` and `controls` states the compiled token as the fallback of each
  shared role it reads. A recipe drawn in a shadow root whose host declares no tokens, as the
  embeddable editor's can be, resolves to the shared value where it resolved to nothing. A root
  that declares the tokens renders as before.
- `custom-properties.inherit` gives a shadow root every token without declaring one on the host
  element, so a value an embedding page sets on any ancestor reaches the component.
- The adoption check covers four more contracts of a component's shadow root: the shared icon
  colours, reduced motion, the ban on text-area resizing, and an unscoped native-choice rule where
  the root holds a checkbox or radio button. It also refuses `rem` lengths in a component's own
  styles and Tailwind's `transition` utilities, which carry a duration and easing of their own.
- The icon check also refuses the text glyphs ▼ ▲ ◀ ▶ ◂ ✖ ✗ ✘ ✔. A mark explained in a sentence
  is text, so a legend may still name one.
- `authoring.compact-text-area` is the compact control for a text area that grows from one line.
  Its block padding centres one line in the control height, so the text sits where an input's does.
- A hovered tab takes the primary text colour over a line in the rule colour. Only the open tab
  takes the theme colour, so a tab under the pointer no longer reads as open.
- The editor's proportional element insets use the element query container's inline size.
  Headings, nested content and occurrence controls therefore share one alignment instead
  of resolving percentage insets against progressively narrower containing blocks.
- `surfaces/layout-resilience.mjs` is one implementation of the layout checks that CED, CEE,
  the term picker and Workspace each carried a copy of: reflow at 320 CSS px, a 640 by 400
  viewport for 200% zoom, WCAG text spacing, placeholder contrast, and the contrast of field
  boundaries, icons, focus indicators and selection marks. Where the copies differed it takes
  the strictest behaviour. Every colour resolves through a canvas, so a `color(srgb ...)` tint
  measures as the light colour it is, and reflow looks for text cut off as well as text drawn
  over other text. A repository adopts it with `layoutHelper` in `.ui-surfaces.json`.
  `--sync-surfaces` writes the copy, and the adoption check refuses one whose bytes differ.
  `npm run test:browser` runs the checks against fixture pages, and CI runs it after the
  package tests.
- The adoption check counts each consumer's recorded accessibility exceptions: entries in a
  browser suite's exception lists, axe rules switched off, and template accessibility lint rules
  disabled. `--strict` fails on any the base revision does not record, so an exception can be
  removed but not added.
- `patterns.resource-card` sets its three control rows as a minimum height, where it had fixed the
  height, and `patterns.resource-card-meta` wraps a closing line too long for the card, where it
  had cut the line with an ellipsis. A card whose line fits renders as before. A card whose line
  was cut, as under WCAG's text spacing, grows by the lines it needs, and the cards beside it in
  the row grow with it. Workspace's grid view and OpenView's folders use both recipes.
- The icon registry draws from lucide-static 1.69.0, up from 1.47.0. None of the 95 Lucide icons
  it uses changed across those releases, so every icon renders as before. Only the header of each
  generated file names the new version.
- `patterns.selected-outline` and `patterns.selected-frame` take an optional colour, which defaults
  to `var(--cedar-color-primary)` as before. A consumer whose root never declares the tokens passes
  the colour with its fallback, as CEE's current page chip does; without one the line resolves to
  nothing there.
- `control-border-default` is `rgba(0, 0, 0, 0.45)`, up from 0.38. It measures 3.35:1 on
  `surface-raised` and 3.31:1 on `surface-subtle`, and 3.09:1 where a white control sits on a
  `surface-subtle` panel, so control outlines meet WCAG 1.4.11's 3:1 threshold. At 0.38 they
  measured 2.68:1 and 2.65:1. Every consumer's text inputs and outlined controls draw a darker
  outline, and the contrast test no longer records the two pairs as known failures. A first step
  to 0.44 reached 3:1 on both surfaces but measured 2.99:1 for a white control on a panel, which
  the browser components' rendered boundary checks found and the contrast test now measures.
- The contrast test checks control outlines, the focus ring, icons and state indicators on the
  surfaces they are drawn on against WCAG 1.4.11's 3:1 threshold for non-text contrast.
- The icon registry has a `drag` icon, Lucide's `grip-vertical`, for a handle that reorders by
  dragging. The designer's handles drew `list`, the Workspace list-view icon.
- `spacing.$target-size-minimum` is WCAG 2.2's 24px minimum target, for a control that its own
  content would make smaller. The designer's template description box is the first to use it. It
  is a Sass value only, so the compiled stylesheets do not change.
- The focus-ring check covers a consumer without npm. Each page that links the vendored
  stylesheets is a root, so it must link the vendored `focus.css` as well, and the copy must
  include that file. The MCP session page is the one such page.
- The README describes the two control line heights as the body and compact text lines too,
  which is how menus, tabs, notices, validation summaries and resource cards already use them.
- `controls.focus-states`, also compiled as `focus.css`, draws the shared focus ring on everything
  focusable at a root that includes it. Its zero specificity replaces only the browser's own ring,
  which Chrome on macOS paints in the system accent blue. Every application and shadow-rooted
  component now includes it, and the adoption check fails a root that does not.
- The rendered surface walk moves to walk 3: a focused element that shows the browser's own ring
  (`outline-style: auto`) is reported as `outline-style` drift. Walk 2 skipped it.
- `controls.filter-chip`, `filter-chip-active`, `filter-chip-segment` and `filter-chip-clear` draw
  the filter Workspace shows above a resource list: a pill holding the filter's value and a
  chevron, and, once the filter is on, a segment that clears it. `patterns.filter-popover` and
  `patterns.filter-popover-footer` draw the panel the chip opens. `controls.plain-action` draws an
  action with no box, as Workspace draws its ordinary buttons, for the panel's Clear all and Cancel.
  Each recipe draws every state itself, so the term picker, whose ordinary buttons are filled,
  draws the same chip as Workspace.
- `patterns.validation-summary` keeps its count line in view while a long list scrolls beneath it,
  so an open notice can be closed without scrolling back to its top. The count now carries the
  notice's top spacing and paints the notice's surface, which each tone sets once as
  `--_cedar-validation-surface`. A host that gives the notice another surface sets that property,
  so the count follows. The notice's size and spacing are unchanged.
- The `go-to` icon, Lucide's `arrow-right`, marks a link that moves to another place in the same
  application. `external` remains the icon for a link that opens in a new tab.
- The `spacing` recipes `element-narrow-inset` (4%) and `element-narrow-heading-inset` (8%) hold
  the editor's proportional element insets in a narrow component, and `spacing.apply` accepts
  `--_cee-element-body-inset`. The editor had stated both percentages directly.
- `patterns.drag-placeholder` fades the item a drag will drop. The designer's outline and child
  picker each spelled out their own opacity, 0.25 and 0.3; both now take 0.25.
- `spacing.$designer-outline-chevron-size` names the 12px chevron that collapses an element in the
  designer's outline, which no shared icon size fits.
- `spacing.$template-header-field-width` is removed. It sized the identifier column of the
  designer's template header, and the designer now edits a template's or element's identifier in
  its metadata settings. No other consumer read it.
- A resource card's name sits on the 21px body text line, like other 14px text, rather than the 20px
  line it had carried since it was a Workspace literal.
- `patterns.spinner` draws the continuous progress indicator OpenView and Monitoring each copied,
  and owns its rotation, so `motion-duration-spinner` is retired. Its arc takes the theme colour;
  Monitoring's had been grey.
- `patterns.icon-button($size)` draws an icon-only button's box: `small` (24px) for row actions and
  handles, `default` at the control height.
- The `spacing` export names the box sizes no role describes, for the designer, Workspace and the
  editor, and gains the `control-reserve` recipe and `padding-top` as a recipe property. A consumer
  reads a named size instead of a spacing step or control height whose value matches.
- `resource-card-icon` and `resource-card-heading` size their slot with `icon-size-large`, the
  settings-dialog badge and the save-state dot with sizes of their own. Each renders as before.
- A status text colour may fill a small indicator. A rule colour never draws text.
- `--strict` fails on a token that only one consumer reads, counting the recipes each consumer
  includes and the compiled stylesheets it imports. The JSON report names each such token and its
  reader under `singleReaderTokens`. The `Unused tokens` workflow is now `Token readers`.
- `shadow-dialog` is retired for `shadow-overlay`, so a dialog floats like a menu. Its backdrop already
  separates it from the page.
- `status-unsaved-dot` is retired for `status-warning-text`. The save-state mark turns from yellow
  `#eab308` to amber `#b45309`, and its contrast on white rises from 1.9:1 to 5.0:1.
- `motion-ease-enter` is retired for `motion-ease-standard`. Only the designer read it, for three
  fade-ins, and both curves decelerate.
- `table-row-height` is retired for `spacing.$table-row-height`, the same 44px derived from the
  default control height and `space-1`.
- `textarea-min-rows-default` is retired. Only the embeddable editor read it, as the default of its
  own `--cedar-textarea-min-rows` host property, so the editor now states that default itself.
- The Sass modules and their font faces sit under `scss/`, and the sources of the compiled
  stylesheets under `css/`, each named after the file it builds. The export names are unchanged,
  but they now resolve only through the package's `exports`: Angular's builder reads it, and a
  direct `sass` build needs the package importer, because a load path alone no longer finds them.
  A path into the package that bypasses `exports`, such as `fonts/_roboto-400.scss`, has moved.
- The type scale is four sizes. `font-size-large` (18px) replaces `font-size-element-heading` and
  the 20px `font-size-heading`, so a section break takes the size of a nested element's heading and
  no longer outranks the element that contains it. Both names are retired.
- The artifact title's floor rises from 19px to 20px, keeping a title above every heading on a
  narrow host.
- `line-height-tight`, 1, for an icon, caret, badge or one-line label whose box is exactly its type
  size. CEE, CED, CETP and Monitoring each set that value locally.
- `patterns.section-heading`, `patterns.notice` with `notice.css`, and `controls.secondary-action`
  with `secondary-action.css`.
- The breadcrumb trail mutes its ancestors, links included, and colours the current location.
- Validation-summary issue lines take no control box and no hover fill.
- The duplicate `compact-static` and `constraint-row` spacing recipes are gone; use `compact` and
  `compact-row`.
- Adoption policy 4 reads Material's theme inputs, styles that skip the template scan, Tailwind's
  arbitrary properties and further utility families, `className` attributes, SVG text attributes,
  and `.sass`, `.tsx` and `.jsx` files. An interpolated or `@property` override of a shared token is
  refused like a written one.
- A change cannot drop a contracted surface whose source remains, and a contract must suit the kind
  of element it checks.
- `patterns.visually-hidden` and `patterns.tooltip-surface`, with `tooltip.css` for plain-CSS hosts.
- The `fonts` export embeds the 400 and 500 faces only; nothing used the 300 weight.
- The rendered surface check also reads paint: backgrounds, borders, outlines and box shadows take
  only the vocabulary's colours. Generated `::before` and `::after` text, placeholders and SVG
  labels are checked as text, the shared family needs a loaded face for each weight a surface uses,
  and visually hidden text is skipped.
- Adoption policy 3 reads focus outlines, single-corner radii, opacity, easing, `color-mix()`, a
  z-index marked important and negative lengths. `--upgrade-policy` moves a repository up one step.
- `--strict` fails on baseline allowances the code no longer needs, on a pinned package that lacks
  a token the repository reads, and on a pin naming a commit the checkout does not have. The
  version report compares pins with the version the checkout's head publishes under.
- The `Unused tokens` workflow checks every consumer for a reader of each token.
- CETP, Monitoring and Bridging own surface registries with rendered contracts, and the check now
  requires all three, with Monitoring's and Bridging's literal routes registered as OpenView's are.
- The adoption check reads a page's style elements and inline scripts. A consumer without npm pins
  the package through a vendored copy of its compiled stylesheets and a manifest of their digests,
  and the session page `cedar-cee-mcp` serves is checked that way. `--repo` takes a path under the
  workspace.
- `patterns.save-state-dot` and `save-state-dot-modified`, and `save-state.css` for plain-CSS hosts,
  draw the hollow and filled save-state mark.
- The authoring recipes take their weight fallbacks from the tokens, and the settings badge and
  check use the pill radius and the small icon size; the emitted values are unchanged.
- The breadcrumb trail keeps one weight, and every tab and authoring label is muted medium. A tab
  row's first label starts on the content edge.
- The `spacing` export holds the finite spacing recipes, and the adoption check rejects spacing
  arithmetic and unresolved Sass aliases in consumers.
- Registered pages, menus, dialogs and summaries are walked against the scale as rendered.
  Checkbox marks count as glyphs.
- `controls.search-clear-indicator` themes a search field's clear button.
- A local adoption run compares each repository with its upstream branch, as CI does.
- The vocabulary is 61 tokens, down from 196. The palette steps, the accent and contrast entries,
  and every component-tier alias are no longer emitted; the recipes read the spacing scale and the
  colour roles directly. `tools/retired-tokens.json` names the replacement for each retired token.
- The type scale is five sizes: the 15px lead and the 34px display size are retired.
- One corner radius (`radius`, 4px) and `radius-pill` replace the control, dialog, menu and
  authoring radii. One rule colour replaces the light rule and the table divider, and one control
  outline replaces the `#777` and `#ccc` borders.
- `color-primary-strong`, `text-title`, `surface-subtle`, `row-height-compact`, `shadow-overlay`,
  `shadow-dialog` and `line-height-heading` are the roles that absorbed the retired tokens.
- Ordinary listing rows are 44px with a 4px cell gutter, which every Workspace table already drew
  through local overrides.
- `patterns.tabs` and `patterns.tab` draw every tab row, and `custom-properties.declare` declares
  the shared properties on a component's own shadow host.
- The adoption check rejects a consumer that redefines a shared token, names the replacement for a
  retired one, and fails when a token has no consumer.

## First Snapshot (2026-09-15)

- CEDAR's font stack, type scale, brand palettes and neutrals, extracted from the
  three copies that had been holding them: the embeddable editor's `_cee-tokens.scss`, the term
  picker's verbatim copy of it, and the designer's hand translation into CSS custom properties.
- The advisory colour is `#b45309`. The editor chose it deliberately, where the picker's copy had
  kept the `#856404` the editor started from.
- The type scale gains the 18px step a nested element's heading takes, which the editor stated in a
  comment and every consumer then wrote out as a literal.
