import test from 'node:test';
import assert from 'node:assert/strict';
import * as sass from 'sass';
import { readFileSync } from 'node:fs';

const compile = (body) => sass.compileString(`@use 'spacing'; @use 'tokens'; ${body}`, { loadPaths: ['scss'] }).css;

test('spacing recipes emit nothing until selected and reject arbitrary values and token assignments', () => {
  assert.equal(compile(''), '');
  for (const args of ['padding, 13px', 'padding, invented', '--cedar-space-1, compact-cell', 'color, compact-cell'])
    assert.throws(() => compile(`a { @include spacing.apply(${args}); }`));
});

test('every finite spacing recipe compiles without consumer Sass variables', () => {
  const source = readFileSync('scss/_spacing.scss', 'utf8');
  const names = [...source.matchAll(/^  ([\w-]+):/gm)].map((m) => m[1]);
  assert.ok(names.length > 0);
  for (const name of names) assert.ok(compile(`a { @include spacing.apply(padding, ${name}); }`).includes('padding:'));
});

test('control alignment retains the existing geometry without local arithmetic', () => {
  assert.match(compile('a { @include spacing.apply(padding, view-switch); }'), /space-1\) \* 1.25/);
  assert.match(
    compile('a { @include spacing.apply(padding, compact-cell); }'),
    /padding: var\(--cedar-space-0-5\) var\(--cedar-space-1\)/,
  );
  assert.match(compile('a { @include spacing.apply(padding, preview-select); }'), /space-2\) \* 3.75/);
  assert.match(
    compile('a { @include spacing.apply(--_cee-element-body-inset, element-narrow-inset); }'),
    /--_cee-element-body-inset: 4cqi/,
  );
  assert.match(
    compile('a { @include spacing.apply(--_cee-element-heading-inset, element-narrow-heading-inset); }'),
    /--_cee-element-heading-inset: 8cqi/,
  );
});

test('named measurements say what a size is for and follow density where a control does', () => {
  const css = compile(
    'a { small: spacing.$icon-button-small; target: spacing.$target-size-minimum; choice: spacing.$native-choice-size; icon-cell: spacing.$designer-icon-cell-width; cell: spacing.$designer-control-cell-width; brand: spacing.$brand-mark-size; chevron: spacing.$designer-outline-chevron-size; }',
  );
  assert.match(css, /small: 24px/);
  assert.match(css, /target: 24px/);
  assert.match(css, /choice: 13px/);
  assert.match(css, /icon-cell: 32px/);
  assert.match(css, /chevron: 12px/);
  assert.match(css, /brand: 36px/);
  // The designer's stacking positions stay between the shared layers they are placed among.
  const layers = compile(
    'a { toggle: spacing.$designer-settings-toggle-layer; library: spacing.$designer-library-layer; }',
  );
  assert.match(layers, /toggle: 11/);
  assert.match(layers, /library: 30/);
  // An authoring density re-points the default control height, so the column must read the property.
  assert.match(css, /cell: calc\(var\(--cedar-control-height-default\) \+ 2 \* var\(--cedar-space-2\)\)/);
  assert.match(
    compile('a { @include spacing.apply(padding-top, control-reserve); }'),
    /padding-top: var\(--cedar-control-height-default\)/,
  );
});

test('occurrence hit areas retain the glyph and inset relationship', () => {
  const css = compile(
    'a { width: spacing.$occurrence-action-size; padding: tokens.$space-1-5; glyph: tokens.$icon-size-default; }',
  );
  const px = (name) => Number(css.match(new RegExp(`${name}: (\\d+)px`))[1]);
  assert.equal(px('width'), 32);
  assert.equal(px('width'), px('glyph') + 2 * px('padding'));
  assert.match(compile('a { @include spacing.apply(padding, default-control-icon-inset); }'), /padding: 6px/);
  assert.match(compile('a { @include spacing.apply(padding, page-action-icon-inset); }'), /padding: 10px/);
});

test("the editor's occurrence rows are placed by the measurements they line up with", () => {
  const css = compile(
    'a { chip: spacing.$occurrence-chip-height; overlap: -(spacing.$occurrence-row-overlap); heading: -(spacing.$element-heading-height); }',
  );
  assert.match(css, /chip: 26px/);
  assert.match(css, /overlap: -26px/);
  assert.match(css, /heading: -48px/);
});

test('trees indent by one of two named steps, in pixels at every depth', () => {
  const css = compile(
    'a { narrow: spacing.$tree-indent; wide: spacing.$tree-indent-wide; @include spacing.apply(padding-left, term-picker-tree-inset); }',
  );
  assert.match(css, /narrow: var\(--cedar-space-4\)/);
  assert.match(css, /wide: var\(--cedar-space-6\)/);
  assert.match(css, /padding-left: calc\(var\(--_cetp-tree-depth, 0\) \* var\(--cedar-space-4\)\)/);
  assert.doesNotMatch(css, /rem/);
});

test('an icon placed over a control centres on it at every density', () => {
  assert.match(
    compile('a { top: spacing.$control-icon-offset; }'),
    /top: calc\(\(var\(--cedar-control-height-default\) - var\(--cedar-icon-size-small\)\) \/ 2\)/,
  );
});
