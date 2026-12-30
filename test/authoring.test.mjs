import test from 'node:test';
import assert from 'node:assert/strict';
import * as sass from 'sass';
import { rolesOf } from './roles.mjs';

const compile = (body) => sass.compileString(`@use 'authoring'; ${body}`, { loadPaths: ['scss'] }).css;

test('authoring recipes are opt-in and preserve the native control host API', () => {
  assert.equal(compile(''), '');
  const css = compile('input { @include authoring.compact-control; }');
  for (const role of ['height', 'border', 'radius', 'font-size', 'line-height', 'focus'])
    assert.ok(css.includes(`var(--cedar-control-${role},`), `missing host override: ${role}`);
  assert.match(css, /min-height:/);
  assert.doesNotMatch(css, /(?:^|[;{])\s*height:/);
  assert.match(css, /font-weight: var\(--cedar-font-weight-regular, 400\)/);
});

test('authoring table closes its last row and uses authoring density without fixed control heights', () => {
  const css = compile('.editor { @include authoring.compact-table; @include authoring.density; }');
  assert.match(css, /\.editor table\s*\{[^}]*border-bottom: 1px solid var\(--cedar-border-rule\)/);
  assert.match(css, /padding-block: calc\(var\(--cedar-space-1\) \/ 2\)/);
  assert.match(css, /height: var\(--cedar-row-height-compact\)/);
  assert.match(css, /--cedar-control-height-default: var\(--cedar-control-height-authoring\)/);
  assert.doesNotMatch(css, /overflow: hidden/);
});

test('authoring labels are muted and medium, as form labels are, without forcing label layout', () => {
  const css = compile('label { @include authoring.label-text; }');
  assert.match(css, /font-weight: var\(--cedar-font-weight-medium, 500\)/);
  assert.match(css, /color: var\(--cedar-text-muted\)/);
  assert.doesNotMatch(css, /display:|margin:|font-style: italic/);
});

test('the authoring select arrow is the shared native-select chevron at authoring density', () => {
  const controls = sass.compileString(
    `@use 'controls'; select { @include controls.select-indicator($density: authoring); }`,
    {
      loadPaths: ['scss'],
    },
  ).css;
  assert.equal(compile('select { @include authoring.select-arrow; }'), controls);
});

test('settings dialog actions follow theme states without fixed content height', () => {
  const css = compile('.settings { @include authoring.settings-dialog; }');
  assert.match(css, /background: var\(--cedar-color-primary-strong\)/);
  assert.match(css, /gap: var\(--cedar-space-3\)/);
  assert.match(css, /font-weight: var\(--cedar-font-weight-medium/);
  assert.match(css, /top: clamp\(var\(--cedar-space-2, 8px\), 5dvh, 40px\);/);
  assert.match(css, /transform: translateX\(-50%\);/);
  assert.match(css, /@media \(max-height: 360px\)[\s\S]*\.settings \.settings-dialog-panel[\s\S]*overflow-y: auto;/);
  assert.match(css, /@media \(max-height: 360px\)[\s\S]*\.settings \.settings-dialog-header[\s\S]*position: static;/);
  assert.doesNotMatch(rolesOf(css), /#[0-9a-f]{3,8}\b/i);
});

// The value a property takes on an element matched by `selector` at one specificity, applying the
// rules of the compiled sheet in source order, as the cascade does when specificity ties. A rule
// inside `@media` applies only when `matches` accepts its condition.
const cascaded = (css, selector, property, matches) => {
  let value;
  const visit = (block, applies) => {
    for (const [, prelude, body] of block.matchAll(/([^{}]+)\{((?:[^{}]|\{[^{}]*\})*)\}/g)) {
      const head = prelude.trim();
      if (head.startsWith('@media')) {
        visit(body, applies && matches(head));
      } else if (applies && head.split(',').some((s) => s.trim() === selector)) {
        for (const [, v] of body.matchAll(new RegExp(`(?:^|;)\\s*${property}:\\s*([^;]+)`, 'g'))) {
          value = v.trim();
        }
      }
    }
  };
  visit(css, true);
  return value;
};

test('the settings dialog header stays pinned except in a short window, where it scrolls away', () => {
  const css = compile('.settings { @include authoring.settings-dialog; }');
  const header = '.settings .settings-dialog-header';
  const tall = () => false;
  const short = (media) => media.includes('max-height: 360px');
  assert.equal(cascaded(css, header, 'position', tall), 'sticky');
  assert.equal(cascaded(css, header, 'top', tall), '0');
  assert.equal(cascaded(css, header, 'position', short), 'static');
});

test('a compact text area centres one line where a compact input does, and grows by lines', () => {
  const css = compile('textarea { @include authoring.compact-text-area; }');
  assert.match(css, /min-height: var\(--cedar-control-height, var\(--cedar-control-height-default\)\)/);
  // The block padding is half of what the control height leaves beside one line, less the border.
  assert.match(
    css,
    /padding-block: calc\(\(var\(--cedar-control-height, var\(--cedar-control-height-default\)\) - var\(--cedar-control-line-height, var\(--cedar-control-line-height-default\)\)\) \/ 2 - 1px\)/,
  );
  assert.ok(
    css.indexOf('padding-block') > css.indexOf('padding: var(--cedar-space-1)'),
    'block padding follows the shorthand',
  );
});
