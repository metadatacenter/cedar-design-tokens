# CEDAR Design Tokens

[![Test](https://github.com/metadatacenter/cedar-design-tokens/actions/workflows/test.yml/badge.svg?branch=develop)](https://github.com/metadatacenter/cedar-design-tokens/actions/workflows/test.yml)

Shared typography, colors, spacing, controls, fonts and icons for CEDAR's browser
applications and embeddable components. Values are defined in
[`scss/_tokens.scss`](scss/_tokens.scss); framework adapters and shared recipes
apply them to the UI.

See [UI contracts](UI-CONTRACTS.md) for behavior, accessibility and visual review requirements.

## Usage

For local CEDAR development, `cedarcli build frontends` automatically supplies the current token
source, including uncommitted edits, to every consumer. `cedarcli test frontends` performs the
same build and checks without deployment. No publication, manual pin update or follow-up approval
is required. Standalone installs use `@org.metadatacenter/cedar-design-tokens` through the CEDAR
Nexus registry configured in `.npmrc`, with exact versions and lockfiles.
The package is a build-time `devDependency` in published components; it must not
become a runtime dependency of their public npm packages.

For Sass:

```scss
@use '@org.metadatacenter/cedar-design-tokens/tokens' as tokens;

.hint {
  font-size: tokens.$font-size-small;
  color: tokens.$text-muted;
}
```

Angular resolves these package exports directly. With the Sass CLI, use
`--pkg-importer=node` and prefix the import with `pkg:`; a load path alone is insufficient.

For CSS, import through your bundler:

```css
@import '@org.metadatacenter/cedar-design-tokens/custom-properties.css';

.hint {
  font-size: var(--cedar-font-size-small);
  color: var(--cedar-text-muted);
}
```

Generated properties apply to both `:root` and `:host`. A Sass component that renders
into its own shadow root includes `custom-properties.inherit` at the top level of that
root's stylesheet instead:

```scss
@use '@org.metadatacenter/cedar-design-tokens/custom-properties';

@include custom-properties.inherit;
```

Every element inside the root then has each token. A value the embedding page sets on
any ancestor reaches the component, and an unset one takes the compiled value. Declaring
the tokens on `:host` hides the ancestor's value, so only a page that owns its
document uses `custom-properties.declare`.

The recipes in `controls` and `patterns` also state the compiled value as the fallback
of every token they read. A component that declares no tokens can include them.

## Token reference

The current inventory contains **57 CSS tokens**. Names below become Sass
variables (`$space-2`) and CSS properties (`--cedar-space-2`). The
[inventory test](test/inventory.test.mjs) checks the emitted set.

### Typography

| Token                                       | Default                                        | Use                                     |
| ------------------------------------------- | ---------------------------------------------- | --------------------------------------- |
| `font-family`                               | `'CEDAR Roboto', 'Helvetica Neue', sans-serif` | All text, code and identifiers included |
| `font-weight-regular`, `font-weight-medium` | 400, 500                                       | Body; labels and headings               |
| `font-size-small`                           | 12px                                           | Hints and secondary facts               |
| `font-size`                                 | 14px                                           | Body, controls, menus and tabs          |
| `font-size-large`                           | 18px                                           | Section headings                        |
| `font-size-artifact-title`                  | `clamp(20px, 3cqi, 26px)`                      | Page, artifact and dialog titles        |
| `line-height-heading`, `line-height-tight`  | 1.25, 1                                        | Headings; icons and single-line boxes   |

Sizes use pixels so an embedding page's root font size cannot shrink component
text. Titles scale with the nearest eligible query container, with a 20–26px range.

### Colors

| Token                                           | Default               | Use                                        |
| ----------------------------------------------- | --------------------- | ------------------------------------------ |
| `color-primary`                                 | `#0f7686`             | Theme color, links, focus and actions      |
| `color-primary-strong`                          | `#0b6373`             | Primary text on tints; filled-action hover |
| `color-on-primary`                              | `#ffffff`             | Text and icons on filled actions           |
| `text-primary`                                  | `rgba(0, 0, 0, 0.87)` | Body text                                  |
| `text-muted`                                    | `#555555`             | Secondary text and placeholders            |
| `text-title`                                    | `#173f3e`             | Titles                                     |
| `border-rule`                                   | `#d7e0df`             | Dividers and surface outlines              |
| `control-border-default`                        | `rgba(0, 0, 0, 0.45)` | Editable control outlines                  |
| `surface-raised`                                | `#ffffff`             | Pages, cards, menus, dialogs and controls  |
| `surface-subtle`                                | `#f4f6f6`             | Panels, read-only values and hovered rows  |
| `surface-selected`                              | `#e4f1f1`             | Selection and hovered actions              |
| `status-error-text`, `status-error-surface`     | `#b42318`, `#fef3f2`  | Errors                                     |
| `status-warning-text`, `status-warning-surface` | `#b45309`, `#fff8e5`  | Warnings                                   |
| `status-success-text`, `status-success-surface` | `#176b3a`, `#ecfdf3`  | Success                                    |
| `dialog-backdrop`                               | `rgba(0, 0, 0, 0.4)`  | Modal scrim                                |

Use roles for their meaning, not because their current values match. Status colors
need a label or icon; their foreground/background pairs are contrast-tested.
Control outlines, the focus ring, icons and state indicators are tested on the
surfaces they are drawn on against WCAG's 3:1 threshold for non-text contrast.
Palette maps `brand-primary` and `brand-accent`, `material-type-levels` and
`font-family-string` are Sass-only adapter inputs. They are not CSS tokens. The accent
map serves legacy Material M2 adapters. `material-type-levels` holds the size and weight
of each M2 type level, from which OpenView, Monitoring and Bridging build their
Material typography configs.

### Monitoring categories

The opt-in `monitoring` Sass export owns administrative categories separately
from action and status colors. It declares no global styles or core tokens.
`http-method-text(get|post|put|patch|delete)` preserves the method palette;
`trace-text(request|cypher)` and `trace-bar(request|cypher)` own trace labels and
bars independently; `masked-secret-text()` owns masked values. These functions
accept independent `--cedar-monitor-http-<method>-text`,
`--cedar-monitor-trace-<kind>-text`, `--cedar-monitor-trace-<kind>-bar` and
`--cedar-monitor-masked-secret-text` overrides. Equal defaults do not alias roles.

`monitoring.copy-toast-colors` preserves the transient copy confirmation's dark
surface and white text through `--cedar-monitor-copy-toast-surface` and
`--cedar-monitor-copy-toast-text`. The consumer owns when it appears and dismisses;
the colors are independent of primary actions and status messages.

`monitoring.state-opacity(count-note)` preserves the quieter emphasis of a count's
note, with its own `--cedar-monitor-count-note-opacity` override. It does not alias
disabled-control opacity. Text that must stay readable takes the muted text colour instead.

### Controls, spacing and effects

| Token                                                          | Default                          |
| -------------------------------------------------------------- | -------------------------------- |
| `control-height-default`, `control-height-authoring`           | 36px, 32px                       |
| `control-line-height-default`, `control-line-height-authoring` | 21px, 18px                       |
| `control-disabled-opacity`                                     | 0.45                             |
| `focus-ring-width`, `focus-ring-offset`                        | 2px, 2px                         |
| `row-height-compact`                                           | 28px                             |
| `space-0-5`, `space-1`, `space-1-5`, `space-2`                 | 2px, 4px, 6px, 8px               |
| `space-3`, `space-4`, `space-6`                                | 12px, 16px, 24px                 |
| `radius`, `radius-pill`                                        | 4px, 9999px                      |
| `icon-size-small`, `icon-size-default`, `icon-size-large`      | 16px, 20px, 24px                 |
| `shadow-overlay`                                               | `0 4px 18px rgba(0, 0, 0, 0.13)` |
| `motion-duration-fast`, `motion-duration-normal`               | 120ms, 200ms                     |
| `motion-ease-standard`                                         | `cubic-bezier(0.2, 0, 0, 1)`     |
| `layer-sticky`, `layer-sticky-raised`, `layer-menu`            | 10, 11, 100                      |
| `layer-modal`, `layer-overlay`, `layer-tooltip`                | 1000, 1100, 1200                 |

The half steps `space-0-5` and `space-1-5` belong inside a compact row, chip or
control. `layer-sticky-raised` clears a sticky layer beside it, as the heading of a
pinned column clears the cells beneath it.

`authoring.density` selects authoring control defaults. Explicit host overrides
still win. Ordinary table rows use `spacing.$table-row-height` (44px); compact
rows use `row-height-compact` as a minimum and grow for wrapped content. A control
that its own content would make smaller than WCAG 2.2's 24px minimum target takes
`spacing.$target-size-minimum` as its minimum height. `authoring.compact-text-area`
is the compact control for a text area that grows from one line: its block padding
centres one line in the control height, so its text sits where an input's does.

The two control line heights also set the line height of text outside controls.
`control-line-height-default` is the body line, which menus, tabs, notices,
validation summaries and resource-card names use. `control-line-height-authoring`
is the compact line, for dense text such as provenance, compact card names and
authoring tables. Headings use `line-height-heading` instead.

## Recipes, fonts and icons

Sass recipes are opt-in: consumers choose selectors and retain behavior and layout
constraints. Import each module through the package export, as in the token example.

| Export                                      | Provides                                                                                                                                                                                                                                              |
| ------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [`patterns`](scss/_patterns.scss)           | Titles, menus, filter popovers, dialogs, overlays that fit the viewport, forms, tabs, breadcrumbs, resource cards, validation summaries, read-only specifications, notices, tooltips, scrollbars, drag placeholders and selected and invalid outlines |
| [`controls`](scss/_controls.scss)           | Focus, action/input states, plain actions, filter chips, choice rows and native control indicators                                                                                                                                                    |
| [`authoring`](scss/_authoring.scss)         | Compact controls/tables, labels, entry rows, settings grids, identity facts, dialogs and settings-dialog structure                                                                                                                                    |
| [`spacing`](scss/_spacing.scss)             | Named measurements and derived insets, e.g. `spacing.apply(padding, view-switch)`                                                                                                                                                                     |
| [`base`](scss/_base.scss)                   | Document resets (`no-monospace`, `medium-emphasis`, `no-textarea-resize`, `document`); also available as `base.css`                                                                                                                                   |
| [`motion`](scss/_motion.scss)               | `reduced-motion`; also available as `motion.css`                                                                                                                                                                                                      |
| [`icon-contract`](scss/_icon-contract.scss) | Shared icon foreground, state and Material icon geometry rules; also available as `icon-contract.css`                                                                                                                                                 |

Plain CSS exports include `notice.css`, `tooltip.css`, `secondary-action.css`,
`dialog.css`, `save-state.css`, `validation-summary.css` and `native-choices.css`. Their class
names are defined in the corresponding [`css/`](css/) sources. Load
`custom-properties.css` alongside them.

`patterns.relative-text-line($size: body|small, $single: false)` derives a unitless
line height from the matching text and line roles. Use it where line spacing must
scale with an inherited font size; `$single: true` also reserves one line in `em`.
`controls.focus-frame($color)` reinforces a segmented input's border without
changing its dimensions. `patterns.selected-outline($style: dashed)` marks a
possible selection, such as a drop destination, with the same inset as a selected row.

`controls.focus-ring($color, $inset: true)` draws the ring inside an element whose
container would clip one drawn outside it.

`patterns.viewport-fit($max-width)` keeps an overlay inside the viewport. A dialog
leaves 16px on each side, or 8px in a viewport at most 600px wide. `$size: popover`
leaves 8px in every viewport, for a menu or a small popover. `$property: max-width`
suits an overlay as wide as its content, and `$axis` limits its height as well
(`both`) or instead (`block`). `dialog.css` includes the recipe as a `max-width`.

A tree indents each level by `spacing.$tree-indent` (16px), or by
`spacing.$tree-indent-wide` (24px) where its rows lead with a checkbox.

The opt-in `patterns.selection-tint($primary)` function derives a selected surface
from 12% of the host primary over the raised white surface. It preserves the term picker's
existing tint, which is close to but not exactly the fixed `surface-selected`.
`search-match-tint`, `action-hover-tint` and `term-picker-release-panel-tint` own
separate meanings and currently retain the same blend. They are independent
recipes, not aliases for selection. Each defaults to `var(--cedar-color-primary)`;
an embedding boundary may pass its public primary-color variable. Existing users
of the fixed selection surface keep their current contract.

`patterns.drag-selection-tint($primary)` preserves Workspace's drag rectangle:
13% of the host primary over transparency, so the content underneath stays visible.
It defaults to `var(--cedar-color-primary)` and owns the overlay tint independently
of opaque selected surfaces. The consumer retains the rectangle's border, geometry
and pointer interaction.

Every application and component draws the shared focus ring at each of its roots.
A Sass root includes `controls.focus-states` at its top level, and a plain-CSS root
imports `focus.css`. An application's root is its global build stylesheet. A page
that links vendored stylesheets, as the MCP session page does, is a root of its own
and links the vendored `focus.css`. A document's styles do not reach a shadow tree,
so a component that renders into its own shadow root includes the recipe in that
root's stylesheet. The recipe has zero
specificity: it replaces only the browser's own ring, which Chrome on macOS paints in
the system accent blue, and a control or framework that draws its own focus state
keeps it. The adoption check fails a root without the recipe, and the rendered
surface walk fails a focused element that still shows the browser's ring.

A shadow root also carries the contracts an application takes from its global stylesheet:
`icon-contract.styles`, `motion.reduced-motion`, and `base.document` or
`base.no-textarea-resize`, each at the top level or as its compiled stylesheet. A root
that holds a native checkbox or radio button includes `controls.native-choice` in an
unscoped `input[type='checkbox']` or `input[type='radio']` rule. The adoption check fails
a root that lacks one of them. It also refuses `rem` in the components' own styles,
because `rem` resolves against the embedding page's root element.

A component registers Roboto 400 and 500 by calling `registerFontFaces(document, nonce)`
from the `font-faces` export. Browsers register a face only from the document, never
from a shadow root, so the call puts the faces into the document's head, once for a page
however many components make it. As the styles of an unencapsulated component, they
would also reach every shadow root on the page, where nothing reads them. The Sass
`fonts` export emits the same faces for a stylesheet of the host's own, and
`fonts/regular` and `fonts/medium` emit one weight each. The faces contain no network
URLs. A host without Sass links the compiled `fonts.css` instead. A page that registers
the faces once this way can load each component's host-fonts bundle, which embeds no
copy of them.

Hosted applications can instead import `fonts-hosted.css`. It declares the same faces and
unicode ranges, with content-hashed WOFF2 files under `dist/fonts/`, so the browser downloads
only the subsets used by the page. A bundler resolves those relative URLs; a static host must
copy the `fonts/` directory beside the stylesheet. The embedded exports above remain suitable
for standalone components that must work without additional font requests.

Import `getIcon`, `iconSvg`, `iconStyle` and `IconName` from the `icons` export.
[`icons/manifest.json`](icons/manifest.json) maps semantic names to a pinned Lucide
version. Use this registry rather than local SVG geometry, icon fonts or direct
Lucide imports. Unknown names throw. Icons use 16/20/24px sizes and a 2-unit stroke;
icon-only controls need an accessible name. `icons.svg` supplies SVG symbols for
hosts without JavaScript adapters.

## Host styling and shared values

Keep documented `--cedar-control-*`, `--cedar-specification-*` and `--cetp-*`
overrides working. The supported names are registered in
[`tools/host-properties.json`](tools/host-properties.json); CEE's
[STYLING.md](https://github.com/metadatacenter/cedar-embeddable-editor/blob/develop/STYLING.md)
describes its host API. Generated token properties alone do not promise uniform
runtime theming across every framework adapter.

Do not redefine shared tokens locally or calculate new spacing values in consumers.
Write a padding, margin or gap of whole scale steps from the tokens. Use the `spacing`
recipes for derived measurements. Component layout constraints
remain local; framework dependencies stay in adapters. Add a token only for a new
shared role with at least two consumers, and update the inventory test with it.
Retired names and replacements live in [`tools/retired-tokens.json`](tools/retired-tokens.json).

## Checks and maintenance

From the CEDAR workspace:

```bash
cedarcli check design-tokens --strict
cedarcli check design-tokens --runtime --strict  # selected local reactor source/artifact freshness
cedarcli check design-tokens --repo cedar-embeddable-designer --strict
cedarcli check design-tokens --repo <repo> --prune-baseline
cedarcli check components
```

The adoption check covers source styles, icons, host properties, dependency pins
and surface registration. It rejects new drift and obsolete baseline allowances.
CI compares allowances with the trusted base revision; expanding a baseline beside
a styling change cannot hide it. Use `--all` for existing findings and `--json` for
reports. Rendered difference counts include both contract-property `debt` and
per-surface `scaleDebt` allowances. JSON exposes their sum as `surfaces.debt`, with
`contractDebt` and `scaleDebt` counts beside it; the text report shows the same
breakdown. These are recorded allowances, not results of a browser run.

The check also reports each public mixin, function, spacing recipe and spacing variable
that exactly one consumer reads, directly or through another recipe. The text report
counts them in one line, and `--json` names them under `singleConsumerRecipes`. The
report is advisory and never fails `--strict`.

The same check counts each consumer's recorded accessibility exceptions: an entry in a browser
suite's exception list (`EXCEPTIONS`, `PENDING`, `KNOWN_VIOLATIONS` and similar names), an axe rule
switched off, and an accessibility rule of `@angular-eslint/template` disabled in a template. A
change may remove an exception but not add one, so `--strict` fails on any exception the base
revision does not record. Fix the finding the exception would excuse rather than recording it.
Local `cedarcli build frontends` and `cedarcli test frontends` apply the same style policy
against the current token source for consumers in their build graph. An unpublished token can
therefore be used immediately, without a registry pin update. The report keeps registry findings
visible, while standalone checks and CI still validate the pinned package. That validation
includes the pin's age: `--strict` fails a registry pin that lags the token checkout when `scss/`,
`css/`, `icons/` or the font/icon build scripts changed after the commit it names, because the pinned
package then compiles different styles or assets from the ones local builds use, although every token
keeps its name. Vendored copies retain
their byte checks. The reactor subsequently builds and verifies the actual selected packages.
A matching source pin does not prove a current local build. `--runtime` adds a
read-only comparison with the selected reactor's source fingerprints and artifact
hashes, including uncommitted source inputs. With `--strict`, stale, missing or
invalid runtime evidence fails. It is optional so source-only CI needs no local
runtime; it cannot be combined with options that write baselines or helpers.
This comparison does not inspect HTTP-served bytes. The frontend build verifies
deployment and runs smoke; `check components` separately checks registry delivery.

Opt-in colors use `scaleRoles` registrations: a CSS selector and a central recipe
name, checked against values compiled from `surfaces/roles.scss`. Every registration
must match a visible element in its scenario. Its property must match the recipe
even when a different shared color would pass the general scale check. These roles
honor host overrides and do not permit their colors on unrelated elements.
Literal `scaleDebt` remains for actual reviewed differences and fails when unused.

### Maintained surface registry

Each modern frontend owns `.ui-surfaces.json`. Register surfaces and their source,
selector, scenario, states and browser tests together. Keep IDs stable when labels
change; remove registrations when their surfaces are removed.

```bash
cedarcli check design-tokens --sync-surfaces
cedarcli check design-tokens --surface-inventory "$CEDAR_HOME/output/modern-workspace-ui-inventory.md"
```

Sync copies the central browser helpers into consumer test directories. Never edit
those generated copies. [UI contracts](UI-CONTRACTS.md#verification) explains what
the source gate and rendered tests verify.

### Shared Layout Checks

CED, CEE, the term picker and Workspace check their layouts and what identifies their
controls in the same way. [`surfaces/layout-resilience.mjs`](surfaces/layout-resilience.mjs)
is the one implementation. It measures reflow at 320 CSS px, a 640 by 400 viewport for
200% zoom, WCAG text spacing at 1280 CSS px, the contrast of every placeholder, and the
contrast of every field boundary, icon, focus indicator and selection mark against what
it is drawn on. A repository adopts it by naming the generated copy in its registry,
beside `browserHelper`:

```json
"layoutHelper": "browser/tests/layout-resilience.generated.mjs"
```

Sync writes the copy and its `.d.mts` declaration, and the adoption check refuses a copy
whose bytes differ from the central one. A repository that names no copy is unaffected by
a change to the checks.

A component's spec keeps what is its own: how to reach each state, the scope and the
hosts it leaves out, its selected-item selectors, and its recorded `EXCEPTIONS` and
`SCROLLS_IN_PLACE`. Each test sets the viewport the check measures in, from `VIEWPORTS`,
reaches its state and calls `check(page, expect, request)`. A finding fails unless a
recorded exception names it, and an exception that matches nothing in its state fails
too. A region that scrolls in place must hold a table.

## Development and publishing

Use the Node version in `.nvmrc`. After loading the CEDAR develop profile:

```bash
npm ci
npm test
npm run format:check
```

`npm test` builds the CSS and icons, then runs package tests. After changing token
values, run `npm run surfaces:defaults` to refresh the offline browser defaults.
Checker changes also require `python3 -m unittest discover -s tools -p 'test_*.py'`.
A change to the layout checks also requires `npm run test:browser`, which runs them in
Chromium against fixture pages, each built to produce one finding or none. Install the
browser once with `npx playwright install chromium`.

[Consumer CI](.github/workflows/consumers.yml) tests a candidate tarball against
locked consumer dependencies, including the configured browser and screenshot
suites. It neither publishes nor updates visual baselines.
CEE and Workspace split their full browser suites across four shards. Every shard installs
the same candidate tokens over its consumer's locked dependencies and runs the normal build
and unit checks; all four shards must pass. Other consumers retain one job each.

Publish a pushed `develop` head through:

```bash
cedarcli publish components --component tokens --apply
```

Nexus versions follow `<base>-dev.<UTC-commit-date>.<8-character-head>`; the `dev`
tag identifies the latest publication. For registry delivery, advance consumer pins and lockfiles,
then rebuild to adopt it; local SNAPSHOT builds already use current source automatically.
Non-npm consumers vendor compiled assets with a version and
SHA-256 manifest checked by the adoption gate. See the
[frontend runbook](https://github.com/metadatacenter/cedar-development/blob/develop/ops/FRONTEND-RUNBOOK.md)
for consumer build and deployment procedures.
