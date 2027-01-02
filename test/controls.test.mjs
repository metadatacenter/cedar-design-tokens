import test from 'node:test';
import assert from 'node:assert/strict';
import * as sass from 'sass';
import { readFileSync } from 'node:fs';
import { getIcon } from '../dist/icons.js';
const compile = (source) => sass.compileString(`@use 'controls'; ${source}`, { loadPaths: ['scss'] }).css;
test('pressed and hover recipes exclude both forms of disabled action', () => {
  const css = compile('button { @include controls.action-states; @include controls.primary-action; }');
  for (const selector of css.matchAll(/([^{}]+)\{/g)) {
    if (/:hover|:active/.test(selector[1])) {
      assert.match(selector[1], /:not\(:disabled\):not\(\[aria-disabled=true\]\)/);
    }
  }
  assert.match(css, /:focus-visible/);
  assert.match(css, /opacity: 0\.45/);
});
test('input recipes preserve host focus and error overrides and avoid premature errors', () => {
  const css = compile('input { @include controls.input-states(var(--host-focus), var(--host-error)); }');
  assert.match(css, /outline: 2px solid var\(--host-focus\)/);
  assert.match(css, /outline-offset: 2px/);
  assert.match(css, /\[aria-invalid=true\]/);
  assert.match(css, /border-color: var\(--host-error\)/);
  assert.doesNotMatch(css, /:invalid\b/);
});

test('segmented focus frames preserve the host color and do not change control geometry', () => {
  const css = compile('.clock:focus-within { @include controls.focus-frame(var(--host-focus)); }');
  assert.match(css, /box-shadow: inset 0 0 0 1px var\(--host-focus\)/);
  assert.doesNotMatch(css, /(?:border|outline|padding|height|width):/);
});

test('table density keeps compact action rows at 28px and ordinary controls unclipped', () => {
  const css = sass.compileString(
    `@use 'tokens'; @use 'spacing'; a { default-row: spacing.$table-row-height; authoring-row: tokens.$row-height-compact; default-control: tokens.$control-height-default; authoring-control: tokens.$control-height-authoring; default-padding: tokens.$space-1; authoring-padding: tokens.$space-0-5; }`,
    { loadPaths: ['scss'] },
  ).css;
  const values = new Map([...css.matchAll(/([\w-]+): (\d+)px/g)].map((m) => [m[1], Number(m[2])]));
  assert.equal(values.get('authoring-row'), 28);
  assert.equal(values.get('authoring-padding'), 2);
  assert.ok(values.get('authoring-row') >= 24 + 2 * values.get('authoring-padding'));
  for (const profile of ['default']) {
    assert.ok(
      values.get(`${profile}-row`) >= values.get(`${profile}-control`) + 2 * values.get(`${profile}-padding`),
      `${profile} row clips its controls`,
    );
  }
});

test('overlay layers are ordered within a host stacking context', () => {
  const css = sass.compileString(
    "@use 'tokens'; a { sticky: tokens.$layer-sticky; raised: tokens.$layer-sticky-raised; menu: tokens.$layer-menu; modal: tokens.$layer-modal; overlay: tokens.$layer-overlay; tooltip: tokens.$layer-tooltip; }",
    { loadPaths: ['scss'] },
  ).css;
  const levels = [...css.matchAll(/: (\d+);/g)].map((m) => Number(m[1]));
  assert.equal(levels.length, 6);
  assert.ok(levels.every((n, i) => i === 0 || n > levels[i - 1]));
});
test('reduced motion preserves animation completion and covers pseudo elements', () => {
  const css = sass.compileString("@use 'motion'; @include motion.reduced-motion;", { loadPaths: ['scss'] }).css;
  assert.match(css, /prefers-reduced-motion: reduce/);
  assert.match(css, /\*::before/);
  assert.match(css, /\*::after/);
  assert.match(css, /animation-duration: 0.01ms !important/);
  assert.match(css, /animation-iteration-count: 1 !important/);
  assert.match(css, /transition-duration: 0.01ms !important/);
});

test('choice recipes share typography and grow beyond a minimum row height', () => {
  const css = compile('.choice { @include controls.choice-text; @include controls.choice-row; }');
  assert.match(css, /--cedar-row-height-compact, 28px/);
  assert.match(css, /--cedar-control-font-size, var\(--cedar-font-size, 14px\)/);
  assert.match(css, /--cedar-control-line-height, var\(--cedar-control-line-height-default, 21px\)/);
  assert.match(css, /--cedar-font-weight-regular, 400/);
  assert.match(css, /letter-spacing: normal/);
  assert.doesNotMatch(css, /(?:^|[;{}])\s*height:/m);
});

test('an inset focus ring ends at the edge of its element', () => {
  const ring = (args) => compile(`a { @include controls.focus-ring${args}; }`);
  assert.match(ring(''), /outline: 2px solid var\(--cedar-color-primary, #0f7686\);\s*outline-offset: 2px/i);
  assert.match(ring('($inset: true)'), /outline: 2px solid[^;]*;\s*outline-offset: -2px/);
  assert.match(ring('(var(--host-focus), $inset: true)'), /outline: 2px solid var\(--host-focus\)/);
});

test('native choices use runtime tokens without replacing browser semantics or geometry', () => {
  const css = compile('input { @include controls.native-choice; }');
  assert.match(css, /accent-color: var\(--cedar-color-primary, #0f7686\)/i);
  assert.match(css, /:focus-visible/);
  for (const role of ['focus-ring-width', 'color-primary', 'focus-ring-offset'])
    assert.ok(css.includes(`var(--cedar-${role},`));
  assert.doesNotMatch(css, /(?:appearance|width|height|padding|opacity)\s*:/);
});

test('the select chevron reserves its icon column at the inline inset and follows the host theme', () => {
  const css = compile('select { @include controls.select-indicator; }');
  assert.match(css, /appearance: none/);
  assert.match(
    css,
    /padding-inline-end: calc\(2 \* var\(--cedar-space-3, 12px\) \+ var\(--cedar-icon-size-small, 16px\)\)/,
  );
  assert.equal([...css.matchAll(/var\(--cedar-color-primary, #0f7686\)/gi)].length, 4);
  assert.match(
    css,
    /background-position: right calc\(var\(--cedar-space-3, 12px\) \+ 8px\) center, right calc\(var\(--cedar-space-3, 12px\) \+ 3px\) center/,
  );
  assert.doesNotMatch(css, /url\(/);
});

test('authoring density keeps the tighter control inset and rejects unknown densities', () => {
  const css = compile('select { @include controls.select-indicator($density: authoring); }');
  assert.match(css, /padding-inline-end: calc\(var\(--cedar-space-2, 8px\) \+ var\(--cedar-icon-size-small, 16px\)\)/);
  assert.match(css, /right calc\(var\(--cedar-space-2, 8px\) \+ 3px\) center/);
  assert.throws(() => compile('select { @include controls.select-indicator($density: huge); }'), /Select density/);
});

test('picker indicators paint a registry glyph in the icon role and keep the native control', () => {
  const css = compile("input { @include controls.picker-indicator('field-date'); }");
  assert.match(css, /input::-webkit-calendar-picker-indicator \{/);
  assert.match(css, /background: var\(--cedar-icon-color, var\(--cedar-color-primary, #0f7686\)\)/i);
  const masks = [...css.matchAll(/mask: url\("data:image\/svg\+xml,([^"]+)"\)/g)];
  assert.equal(masks.length, 2);
  // The mask is the registry's calendar, not a copy of it.
  assert.ok(decodeURIComponent(masks[0][1]).includes(getIcon('field-date').body.replace(/\s+/g, ' ')));
  assert.doesNotMatch(css, /appearance/);
  assert.throws(() => compile("input { @include controls.picker-indicator('no-such-icon'); }"), /Unknown CEDAR icon/);
});

test('the native-choices stylesheet themes selects and pickers beneath its root class', async () => {
  const css = readFileSync('dist/native-choices.css', 'utf8');
  assert.match(
    css,
    /\.cedar-native-choices select:not\(\[multiple\]\):not\(\[size\]\):not\(\[data-cedar-select-icon\]\)/,
  );
  assert.match(css, /\.cedar-native-choices :is\(input\[type=date\]/);
  assert.match(css, /\.cedar-native-choices input\[type=time\]::-webkit-calendar-picker-indicator/);
});

test('the root focus recipe replaces only the browser ring and keeps the host focus override', () => {
  const css = compile('@include controls.focus-states;');
  // Zero specificity: any rule a control or framework writes for its own focus state still wins.
  assert.match(css, /^:where\(:focus-visible\) \{/m);
  assert.match(css, /outline: 2px solid var\(--cedar-control-focus, var\(--cedar-color-primary, #0f7686\)\)/i);
  assert.match(css, /outline-offset: 2px/);
  assert.match(compile('@include controls.focus-states(var(--host-focus));'), /outline: 2px solid var\(--host-focus\)/);
  assert.equal(readFileSync('dist/focus.css', 'utf8').replace(/\/\*[\s\S]*?\*\/\s*/g, ''), css + '\n');
});

test('search fields clear with the registry close glyph in the icon role and keep the native button', () => {
  const css = compile('input { @include controls.search-clear-indicator; }');
  assert.match(css, /::-webkit-search-cancel-button/);
  assert.match(css, /background: var\(--cedar-icon-color, var\(--cedar-color-primary, #0f7686\)\)/i);
  assert.match(css, /mask: url\("?'?data:image\/svg\+xml/);
  assert.doesNotMatch(css, /display: none/);
});

test('the secondary action keeps host control overrides and the shared hover', () => {
  const css = compile('button { @include controls.secondary-action; }');
  assert.match(css, /min-height: var\(--cedar-control-height, var\(--cedar-control-height-default, 36px\)\)/);
  assert.match(
    css,
    /border: 1px solid var\(--cedar-control-border, var\(--cedar-control-border-default, rgba\(0, 0, 0, 0\.45\)\)\)/,
  );
  assert.match(css, /color: var\(--cedar-color-primary, #0f7686\)/);
  assert.match(css, /:hover:not\(:disabled\):not\(\[aria-disabled=true\]\)/);
});

test("the button recipes follow a re-pointed colour role and fall back to CEDAR's", () => {
  const css = compile('button { @include controls.secondary-action; @include controls.primary-action; }');
  assert.match(css, /background: var\(--cedar-surface-raised, #ffffff\)/i);
  assert.match(css, /background: var\(--cedar-color-primary, #0f7686\)/i);
  assert.match(css, /color: var\(--cedar-color-on-primary, #ffffff\)/i);
  assert.match(css, /background: var\(--cedar-color-primary-strong, #[0-9a-f]{6}\)/i);
  assert.match(css, /background: var\(--cedar-surface-selected, #e4f1f1\)/i);
  assert.match(css, /outline: 2px solid var\(--cedar-color-primary, #0f7686\)/i);
  assert.doesNotMatch(css, /(?:background|color): #/);
});

test('a plain action draws every state itself, so a host with filled buttons draws it the same', () => {
  const css = compile('button { @include controls.plain-action; }');
  assert.match(css, /border: 0/);
  assert.match(css, /background: transparent/);
  assert.match(css, /color: var\(--cedar-color-primary, #0f7686\)/i);
  assert.match(css, /--cedar-icon-color: var\(--cedar-color-primary, #0f7686\)/i);
  assert.match(css, /font-size: var\(--cedar-font-size, 14px\)/);
  assert.match(css, /min-height: var\(--cedar-control-height-default, 36px\)/);
  assert.match(css, /:hover:not\(:disabled\):not\(\[aria-disabled=true\]\)/);
});

test('a filter chip is a pill whose segments carry the value in body text and the on state in the selection fill', () => {
  const css = compile(
    '.chip { @include controls.filter-chip; } .chip.active { @include controls.filter-chip-active; } ' +
      '.chip > button { @include controls.filter-chip-segment; } .chip > .clear { @include controls.filter-chip-clear; }',
  );
  assert.match(css, /border-radius: var\(--cedar-radius-pill, 9999px\)/);
  assert.match(css, /overflow: hidden/);
  assert.match(css, /\.chip\.active \{[^}]*background: var\(--cedar-surface-selected, #e4f1f1\)/i);
  assert.match(css, /\.chip\.active \{[^}]*border-color: var\(--cedar-color-primary, #0f7686\)/i);
  // The nested hover rules split the segment's block in two, and the later block's values win.
  const segment = [...css.matchAll(/\.chip > button \{([^}]*)\}/g)].map((block) => block[1]).join('');
  const last = (property) => [...segment.matchAll(new RegExp(`(?:^|\\s)${property}: ([^;]+);`, 'g'))].at(-1)?.[1];
  assert.equal(last('border-radius'), '0');
  assert.match(last('color'), /^var\(--cedar-text-primary, /);
  assert.match(segment, /--cedar-icon-color: var\(--cedar-color-primary, #0f7686\)/i);
  assert.match(css, /\.chip > \.clear \{[^}]*border-left: 1px solid var\(--cedar-border-rule, #d7e0df\)/);
});
