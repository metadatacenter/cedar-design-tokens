import test from 'node:test';
import assert from 'node:assert/strict';
import * as sass from 'sass';
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';

const roles = new Set(
  [...readFileSync('dist/custom-properties.css', 'utf8').matchAll(/(--cedar-[\w-]+)\s*:/g)].map((m) => m[1]),
);
const hosts = JSON.parse(readFileSync('tools/host-properties.json', 'utf8'));
const names = [
  'validation-summary',
  'artifact-title',
  'dialog-surface',
  'dialog-placement',
  'dialog-overlay',
  'dialog-actions',
  'menu-icon',
  'menu-text',
  'menu-surface',
  'menu-item',
  'filter-popover',
  'filter-popover-footer',
  'field-label',
  'field-help',
  'field-error',
  'tabs',
  'tab',
  'table-cell',
  'empty-state',
  'info-description-resize',
  'required-mark',
  'breadcrumbs',
  'breadcrumb-separator',
  'resource-grid',
  'resource-card',
  'resource-card-heading',
  'resource-card-icon',
  'resource-card-name',
  'resource-card-meta',
  'save-state-dot',
  'save-state-dot-modified',
  'visually-hidden',
  'tooltip-surface',
  'section-heading',
  'notice',
  'spinner',
  'drag-placeholder',
  'selected-outline',
  'selected-frame',
  'invalid-outline',
  'relative-text-line',
];
for (const name of names) {
  test(`${name} uses registered shared roles and stays opt-in`, () => {
    const css = sass.compileString(`@use 'patterns'; .consumer { @include patterns.${name}; }`, {
      loadPaths: ['scss'],
    }).css;
    for (const role of css.matchAll(/var\((--cedar-[\w-]+)/g))
      assert.ok(roles.has(role[1]) || Object.hasOwn(hosts, role[1].slice(2)), `Unknown role: ${role[1]}`);
    assert.match(css, /^\.consumer/);
    // The menu recipes, and the filter popover built on the menu surface, carry the menu text's fallbacks.
    if (!name.startsWith('menu-') && name !== 'filter-popover') assert.doesNotMatch(css, /#(?:[\da-f]{3})\b|rgb\(/i);
  });
}
test('recipes emit nothing until used', () => {
  assert.equal(sass.compileString("@use 'patterns';", { loadPaths: ['scss'] }).css, '');
});

test('host-derived tint recipes retain distinct semantic entry points and the existing blend', () => {
  for (const name of ['selection-tint', 'search-match-tint', 'action-hover-tint', 'term-picker-release-panel-tint']) {
    const compile = (argument) =>
      sass.compileString(`@use 'patterns'; a { background: patterns.${name}(${argument}); }`, { loadPaths: ['scss'] })
        .css;
    assert.match(compile(''), /color-mix\(in srgb, var\(--cedar-color-primary\) 12%, #ffffff\)/);
    assert.match(compile('var(--host-primary)'), /color-mix\(in srgb, var\(--host-primary\) 12%, #ffffff\)/);
  }
});

test('drag selection remains a translucent overlay and accepts a host primary', () => {
  for (const primary of ['', 'var(--host-primary)']) {
    const css = sass.compileString(`@use 'patterns'; .drag { background: patterns.drag-selection-tint(${primary}); }`, {
      loadPaths: ['scss'],
    }).css;
    assert.equal(
      css,
      `.drag {\n  background: color-mix(in srgb, ${primary || 'var(--cedar-color-primary)'} 13%, transparent);\n}`,
    );
  }
});

test('relative lines preserve inherited type scaling and reserve only an explicitly requested line', () => {
  const compile = (args) =>
    sass.compileString(`@use 'patterns'; a { @include patterns.relative-text-line(${args}); }`, {
      loadPaths: ['scss'],
    }).css;
  for (const size of ['body', 'small']) {
    assert.match(compile(`$size: ${size}`), /line-height: 1.5;/);
    assert.doesNotMatch(compile(`$size: ${size}`), /(?:^|[;{}])\s*height:/);
    assert.match(compile(`$size: ${size}, $single: true`), /height: 1.5em;/);
  }
  assert.throws(() => compile('$size: large'), /Relative text size must be small or body/);
});

test('a possible selection keeps the selected outline geometry and host color', () => {
  const compile = (args) =>
    sass.compileString(`@use 'patterns'; a { @include patterns.selected-outline(${args}); }`, {
      loadPaths: ['scss'],
    }).css;
  assert.equal(compile('$style: dashed'), compile('').replace('1px solid', '1px dashed'));
  assert.match(compile('$color: var(--host-color), $style: dashed'), /1px dashed var\(--host-color\)/);
  assert.throws(() => compile('$style: double'), /Selected outline style must be solid or dashed/);
});

for (const name of ['field-label', 'field-help', 'field-error']) {
  test(`${name} body variant preserves the default recipe except its type role`, () => {
    const compile = (args) =>
      sass.compileString(`@use 'patterns'; .consumer { @include patterns.${name}${args}; }`, {
        loadPaths: ['scss'],
      }).css;
    const defaultCss = compile('');
    assert.equal(compile('($size: small)'), defaultCss);
    assert.equal(
      compile('($size: body)'),
      defaultCss.replace('var(--cedar-font-size-small)', 'var(--cedar-font-size)'),
    );
    assert.throws(() => compile('($size: huge)'), /Form text size must be small or body/);
  });
}

test('offline checker recognizes exactly the generated roles and host overrides', () => {
  const known = JSON.parse(
    execFileSync(
      'python3',
      [
        '-c',
        'import sys,json; sys.path.insert(0,"tools"); from check_adoption import known_css_properties; print(json.dumps(sorted(known_css_properties())))',
      ],
      { encoding: 'utf8' },
    ),
  );
  assert.deepEqual(
    known,
    [
      ...new Set(
        [...roles].map((r) => r.replace('--cedar-', '')).concat(Object.keys(hosts).map((r) => r.replace('cedar-', ''))),
      ),
    ].sort(),
  );
});

test('Info descriptions resize vertically without allowing width changes', () => {
  const css = sass.compileString("@use 'patterns'; .description { @include patterns.info-description-resize; }", {
    loadPaths: ['scss'],
  }).css;
  assert.match(css, /resize: vertical;/);
});

test('dialog content can own padding while retaining the shared surface', () => {
  const compile = (args) =>
    sass.compileString(`@use 'patterns'; .dialog { @include patterns.dialog-surface${args}; }`, {
      loadPaths: ['scss'],
    }).css;
  assert.equal(compile('($padding: 0)'), compile('').replace('padding: var(--cedar-space-6);', 'padding: 0;'));
});

test('dialog placement and overlay anchor modals near the top of the viewport and compile dialog.css', () => {
  const placement = sass.compileString(`@use 'patterns'; dialog { @include patterns.dialog-placement; }`, {
    loadPaths: ['scss'],
  }).css;
  assert.match(placement, /margin-block: clamp\(var\(--cedar-space-2\), 5dvh, 40px\) auto;/);
  assert.match(placement, /margin-inline: auto;/);
  assert.match(placement, /max-height: calc\(100dvh - 2 \* clamp\(var\(--cedar-space-2\), 5dvh, 40px\)\);/);
  const overlay = sass.compileString(`@use 'patterns'; .backdrop { @include patterns.dialog-overlay; }`, {
    loadPaths: ['scss'],
  }).css;
  assert.match(overlay, /align-items: flex-start;/);
  assert.match(overlay, /padding: clamp\(var\(--cedar-space-2\), 5dvh, 40px\) var\(--cedar-space-4\);/);
  const plain = readFileSync('dist/dialog.css', 'utf8');
  assert.match(plain, /margin-block: clamp\(var\(--cedar-space-2\), 5dvh, 40px\) auto;/);
  assert.match(plain, /background: var\(--cedar-dialog-backdrop\);/);
});

for (const name of ['specification-box', 'specification-separator', 'specification-link']) {
  test(`${name} has registered host-overridable roles with standalone fallbacks`, () => {
    const css = sass.compileString(`@use 'patterns'; .reader { @include patterns.${name}; }`, {
      loadPaths: ['scss'],
    }).css;
    for (const role of css.matchAll(/var\((--cedar-[\w-]+)/g)) {
      assert.ok(roles.has(role[1]) || role[1].replace('--', '') in hosts, role[1]);
    }
    if (name === 'specification-box') {
      assert.match(css, /min-height: var/);
      assert.match(css, /flex-wrap: wrap/);
      assert.match(css, /overflow-wrap: anywhere/);
      assert.doesNotMatch(css, /(?:^|[;{])\s*height:/);
    }
  });
}

test('a required mark is raised without enlarging the line box of its label', () => {
  const css = sass.compileString(`@use 'patterns'; sup { @include patterns.required-mark; }`, {
    loadPaths: ['scss'],
  }).css;
  assert.match(css, /line-height: 0/);
  assert.match(css, /vertical-align: baseline/);
  assert.match(css, /position: relative/);
  assert.match(css, /inset-block-start: -0\.4em/);
});

test('breadcrumbs take the large size only when they head a listing, at one weight', () => {
  const compile = (args) =>
    sass.compileString(`@use 'patterns'; nav { @include patterns.breadcrumbs${args}; }`, {
      loadPaths: ['scss'],
    }).css;
  assert.doesNotMatch(compile(''), /font-size/);
  assert.match(compile('($size: heading)'), /font-size: var\(--cedar-font-size-large\)/);
  assert.doesNotMatch(compile(''), /font-weight/);
  assert.throws(() => compile('($size: huge)'), /Breadcrumb size/);
});

test('resource cards share one minimum width and clamp names to two lines', () => {
  const css = sass.compileString(
    `@use 'patterns'; ul { @include patterns.resource-grid; } li { @include patterns.resource-card-name; }`,
    { loadPaths: ['scss'] },
  ).css;
  assert.match(css, /minmax\(min\(100%, 190px\), 1fr\)/);
  assert.match(css, /-webkit-line-clamp: 2/);
  assert.match(css, /line-height: var\(--cedar-control-line-height-default\)/);
  assert.match(css, /max-height: calc\(2 \* var\(--cedar-control-line-height-default\)\)/);
});

const patterns = (source) => sass.compileString(`@use 'patterns'; ${source}`, { loadPaths: ['scss'] }).css;

test('a resource card has a minimum height and grows with a closing line that wraps', () => {
  const card = patterns('li { @include patterns.resource-card; }');
  assert.match(card, /min-height: calc\(3 \* var\(--cedar-control-height-default\) - var\(--cedar-space-1\) \/ 2\)/);
  // A fixed height would cut a wrapped line. A card that aligned itself would stay short beside a
  // grown neighbour, where a row is meant to take the height of its tallest card.
  assert.doesNotMatch(card, /(?<!min-)height:/);
  assert.doesNotMatch(card, /align-self/);
  const meta = patterns('span { @include patterns.resource-card-meta; }');
  assert.match(meta, /white-space: normal/);
  assert.match(meta, /overflow-wrap: anywhere/);
  assert.doesNotMatch(meta, /text-overflow|overflow: hidden/);
});

test('a trail mutes its ancestors, links included, and colours the current location', () => {
  const css = patterns('.trail { @include patterns.breadcrumbs; }');
  assert.match(css, /\.trail a:not\(\[aria-current\]\) \{\s*color: var\(--cedar-text-muted\)/);
  assert.match(css, /\.trail \[aria-current\] \{\s*color: var\(--cedar-color-primary\)/);
});

test('summary issue lines take no hover fill over a host button rule', () => {
  const css = patterns('.summary { @include patterns.validation-summary; }');
  assert.match(css, /\.summary button:hover:not\(:disabled\):not\(\[aria-disabled=true\]\)[^{]*\{\s*background: none/);
});

test('a summary keeps its count in view over a long list, on its own tone', () => {
  const css = patterns('.summary { @include patterns.validation-summary; }');
  assert.match(
    css,
    /\.summary summary \{[^}]*position: sticky;[^}]*top: 0;[^}]*background: var\(--_cedar-validation-surface\)/,
  );
  assert.match(css, /\.summary \{[^}]*--_cedar-validation-surface: var\(--cedar-status-error-surface\)/);
  assert.match(
    css,
    /\.summary\.validation-summary--warning \{[^}]*--_cedar-validation-surface: var\(--cedar-status-warning-surface\)/,
  );
});

test('notices take a status pair or the information roles, and refuse other tones', () => {
  const css = patterns('.a { @include patterns.notice; } .b { @include patterns.notice(error, $boxed: true); }');
  assert.match(
    css,
    /\.a \{[^}]*color: var\(--cedar-color-primary-strong\);[^}]*background: var\(--cedar-surface-selected\)/,
  );
  assert.match(
    css,
    /\.b \{[^}]*border-radius: var\(--cedar-radius\);[^}]*background: var\(--cedar-status-error-surface\)/,
  );
  assert.throws(() => patterns('.c { @include patterns.notice(alarm); }'), /Notice tone/);
});

test('an icon button is a small box for row actions or the control height, nothing else', () => {
  const small = patterns('a { @include patterns.icon-button; }');
  for (const property of ['width', 'min-width', 'height', 'min-height'])
    assert.match(small, new RegExp(`\\b${property}: 24px`));
  assert.match(small, /padding: 0/);
  assert.match(
    patterns('a { @include patterns.icon-button(default); }'),
    /height: var\(--cedar-control-height, var\(--cedar-control-height-default\)\)/,
  );
  assert.doesNotMatch(small, /color|background|border/);
  assert.throws(() => patterns('a { @include patterns.icon-button(large); }'), /Icon button size/);
});

test('a drag placeholder fades the item it stands for and draws nothing else', () => {
  assert.equal(patterns('a { @include patterns.drag-placeholder; }').trim(), 'a {\n  opacity: 0.25;\n}');
});

test('a selected item is outlined inside its border and an invalid card just outside it', () => {
  assert.equal(
    patterns('a { @include patterns.selected-outline; }').trim(),
    'a {\n  outline: 1px solid var(--cedar-color-primary);\n  outline-offset: -1px;\n}',
  );
  // A focusable control draws the same line as a shadow, leaving the outline to the focus ring.
  assert.equal(
    patterns('a { @include patterns.selected-frame; }').trim(),
    'a {\n  box-shadow: inset 0 0 0 1px var(--cedar-color-primary);\n}',
  );
  // A root that never declares the tokens passes the colour with its fallback.
  assert.equal(
    patterns('a { @include patterns.selected-frame(var(--cedar-color-primary, #0f7686)); }').trim(),
    'a {\n  box-shadow: inset 0 0 0 1px var(--cedar-color-primary, #0f7686);\n}',
  );
  assert.equal(
    patterns('a { @include patterns.selected-outline(var(--cedar-color-primary, #0f7686)); }').trim(),
    'a {\n  outline: 1px solid var(--cedar-color-primary, #0f7686);\n  outline-offset: -1px;\n}',
  );
  assert.equal(
    patterns('a { @include patterns.invalid-outline; }').trim(),
    'a {\n  outline: 2px solid var(--cedar-control-error, var(--cedar-status-error-text));\n  outline-offset: 1px;\n}',
  );
});

test("a resource card's type icon sits in an icon slot", () => {
  const css = patterns('a { @include patterns.resource-card-heading; } b { @include patterns.resource-card-icon; }');
  assert.match(css, /min-height: var\(--cedar-icon-size-large\)/);
  assert.match(css, /flex: 0 0 var\(--cedar-icon-size-large\)/);
  assert.doesNotMatch(css, /--cedar-space-6/);
});

test('a tooltip keeps the shared surface in a shadow root whose host declares no properties', () => {
  const css = patterns('a { @include patterns.tooltip-surface; }');
  assert.match(css, /background: var\(--cedar-surface-raised, #ffffff\)/);
  assert.match(css, /color: var\(--cedar-text-primary, rgba\(0, 0, 0, 0\.87\)\)/);
  assert.match(css, /border: 1px solid var\(--cedar-border-rule, #d7e0df\)/);
});

test('the spinner turns its own keyframes and draws its arc in the theme colour', () => {
  const css = patterns('.ring { @include patterns.spinner; }');
  assert.match(
    css,
    /\.ring \{[^}]*border-top-color: var\(--cedar-color-primary\)[^}]*animation: cedar-spinner-turn 2s linear infinite/,
  );
  assert.match(css, /^@keyframes cedar-spinner-turn \{/m);
});

test('a Material menu item takes the shared inline inset whichever stylesheet comes later', () => {
  const css = sass.compileString(`@use 'patterns'; .item { @include patterns.menu-item; }`, {
    loadPaths: ['scss'],
  }).css;
  for (const side of ['leading', 'trailing', 'with-icon-leading', 'with-icon-trailing'])
    assert.match(css, new RegExp(`--mat-menu-item-${side}-spacing: var\\(--cedar-space-3\\)`));
  assert.match(css, /padding: var\(--cedar-space-2\) var\(--cedar-space-3\)/);
});

test('a Material menu surface carries shared menu panel and item typography tokens', () => {
  const css = patterns('.menu { @include patterns.menu-surface; }');
  for (const prop of [
    '--mat-menu-container-color: var(--cedar-surface-raised)',
    '--mat-menu-container-shape: var(--cedar-radius)',
    '--mat-menu-container-elevation-shadow: var(--cedar-shadow-overlay)',
    '--mat-menu-item-label-text-color: var(--cedar-color-primary)',
    '--mat-menu-item-label-text-font: var(--cedar-font-family)',
    '--mat-menu-item-label-text-size: var(--cedar-font-size)',
    '--mat-menu-item-label-text-weight: var(--cedar-font-weight-regular)',
    '--mat-menu-item-label-text-line-height: var(--cedar-control-line-height-default)',
    '--mat-menu-item-label-text-tracking: normal',
    '--mat-menu-item-icon-color: var(--cedar-color-primary)',
  ]) {
    assert.ok(css.includes(prop), `missing ${prop}`);
  }
});

test('scrollbar recipe guards standard properties so Chromium keeps custom webkit tracks and rejects unknown styles', () => {
  const compact = patterns('.scroll { @include patterns.scrollbar($style: compact); }');
  assert.match(compact, /@supports not selector\(::-webkit-scrollbar\)\s*\{[^}]*scrollbar-width: thin/);
  assert.match(compact, /\.scroll::-webkit-scrollbar\s*\{[^}]*width: 6px;[^}]*height: 6px/);
  assert.match(compact, /\.scroll::-webkit-scrollbar-thumb:hover\s*\{[^}]*background: var\(--cedar-text-muted\)/);

  const inset = patterns('.scroll { @include patterns.scrollbar($style: inset); }');
  assert.match(
    inset,
    /@supports not selector\(::-webkit-scrollbar\)\s*\{[^}]*scrollbar-color: var\(--cedar-border-rule\) transparent/,
  );
  assert.match(inset, /\.scroll::-webkit-scrollbar\s*\{[^}]*width: 11px/);
  assert.match(
    inset,
    /\.scroll::-webkit-scrollbar-thumb\s*\{[^}]*background-clip: content-box;[^}]*border: 3px solid transparent/,
  );
  assert.match(inset, /\.scroll:hover::-webkit-scrollbar-thumb\s*\{[^}]*background: var\(--cedar-text-muted\)/);

  assert.throws(() => patterns('.scroll { @include patterns.scrollbar($style: wide); }'));
});

test('only the open tab takes the theme colour; a hovered tab darkens over a rule-coloured line', () => {
  const css = sass.compileString(`@use 'patterns'; .tab { @include patterns.tab; }`, { loadPaths: ['scss'] }).css;
  const rule = (selector) => {
    const escaped = selector.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    return css.match(new RegExp(`${escaped}\\s*\\{([^}]*)\\}`))?.[1] ?? '';
  };
  const hovered = rule('.tab:hover:not([aria-selected=true])');
  assert.match(hovered, /color: var\(--cedar-text-primary\)/);
  assert.match(hovered, /border-bottom-color: var\(--cedar-border-rule\)/);
  assert.doesNotMatch(hovered, /--cedar-color-primary/);
  assert.match(rule('.tab[aria-selected=true]'), /color: var\(--cedar-color-primary\)/);
  assert.doesNotMatch(css, /\.tab:hover\s*\{/);
});
