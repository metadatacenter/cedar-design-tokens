import test from 'node:test';
import assert from 'node:assert/strict';
import * as sass from 'sass';
import { readFileSync } from 'node:fs';

const compile = (body) => sass.compileString(`@use 'base'; ${body}`, { loadPaths: ['scss'] }).css;

test('base document resets emit nothing until included', () => {
  assert.equal(compile(''), '');
});

test('base.document covers monospace, medium emphasis and textarea resizing, matching base.css', () => {
  const css = sass.compile('css/base.scss').css;
  assert.match(css, /code,\s*pre,\s*kbd,\s*samp\s*\{\s*font-family: inherit;/);
  assert.match(css, /strong,\s*b\s*\{\s*font-weight: var\(--cedar-font-weight-medium, 500\);/);
  assert.match(css, /textarea,\s*textarea\.mat-mdc-input-element\s*\{\s*resize: none;/);
  assert.equal(css.trim(), readFileSync('dist/base.css', 'utf8').trim());
});

test('individual base mixins can be selected without forcing medium emphasis onto authored rich text', () => {
  const css = compile('@include base.no-monospace; @include base.no-textarea-resize;');
  assert.match(css, /font-family: inherit/);
  assert.match(css, /resize: none/);
  assert.doesNotMatch(css, /font-weight:/);
});
