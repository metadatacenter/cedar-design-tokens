import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { icons, iconNames, getIcon, iconSvg, iconStyle } from '../dist/icons.js';
const manifest = JSON.parse(await readFile(new URL('../icons/manifest.json', import.meta.url)));
const aliases = JSON.parse(await readFile(new URL('../icons/aliases.json', import.meta.url)));
test('every semantic icon uses the exact pinned Lucide geometry', async () => {
  for (const [name, source] of Object.entries(manifest)) {
    const upstream = await readFile(
      new URL(`../node_modules/lucide-static/icons/${source}.svg`, import.meta.url),
      'utf8',
    );
    assert.equal(getIcon(name).body, upstream.match(/<svg\b[^>]*>([\s\S]*?)<\/svg>/)[1].trim(), name);
    assert.ok(!/script|href=|onload=|url\(/i.test(iconSvg(name)));
  }
});
test('unknown and prototype names fail instead of silently drawing a different meaning', () => {
  for (const name of ['unknown', '', '__proto__', 'constructor', '<script>'])
    assert.throws(() => iconSvg(name), /Unknown CEDAR icon/);
});
test('adapters share one semantic vocabulary with explicit compatibility aliases', () => {
  assert.deepEqual([...iconNames].sort(), Object.keys(icons).sort());
  for (const [alias, canonical] of Object.entries(aliases)) assert.deepEqual(getIcon(alias), getIcon(canonical));
  assert.notEqual(getIcon('populate').body, getIcon('artifact-instance').body);
  assert.equal(getIcon('controlledTerms').body, getIcon('field-controlled').body);
  assert.ok(Object.isFrozen(icons));
  assert.ok(Object.isFrozen(getIcon('info')));
});
test('SVG output is decorative, self-contained and inherits color rather than fonts', () => {
  for (const name of iconNames) {
    const svg = iconSvg(name);
    for (const attribute of [
      'viewBox="0 0 24 24"',
      'stroke="currentColor"',
      'fill="none"',
      'aria-hidden="true"',
      'focusable="false"',
      'stroke-width="2"',
    ])
      assert.ok(svg.includes(attribute), `${name}: ${attribute}`);
    assert.ok(!svg.includes('font-family'));
  }
});
test('icon sizing agrees with the emitted shared style tokens', async () => {
  const css = await readFile(new URL('../dist/custom-properties.css', import.meta.url), 'utf8');
  for (const size of ['small', 'default', 'large'])
    assert.ok(css.includes(`--cedar-icon-size-${size}: ${iconStyle[size]}px;`));
  assert.doesNotMatch(css, /--cedar-icon-stroke-width/, 'the stroke is fixed by the registry, not a token');
  assert.equal(iconStyle.strokeWidth, 2);
});
test('the packaged icons retain upstream license attribution', async () => {
  assert.equal(
    await readFile(new URL('../icons/LICENSE', import.meta.url), 'utf8'),
    await readFile(new URL('../node_modules/lucide-static/LICENSE', import.meta.url), 'utf8'),
  );
});

test('SVG sprite exposes the same shared icon geometry for legacy hosts', async () => {
  const sprite = await readFile(new URL('../dist/icons.svg', import.meta.url), 'utf8');
  for (const name of Object.keys(manifest)) {
    assert.ok(sprite.includes('id="' + name + '"'));
    assert.ok(sprite.includes(getIcon(name).body));
  }
});

test('workspace view choices have distinct shared list and grid icons', () => {
  assert.equal(manifest.grid, 'layout-grid');
  assert.notEqual(getIcon('list').body, getIcon('grid').body);
});

test('a drag handle shows a grip rather than the list view icon', () => {
  assert.equal(manifest.drag, 'grip-vertical');
  assert.notEqual(getIcon('drag').body, getIcon('list').body);
});

test('moving within an application and leaving it have distinct icons', () => {
  assert.equal(manifest['go-to'], 'arrow-right');
  assert.notEqual(getIcon('go-to').body, getIcon('external').body);
});

test('duration uses the stopwatch icon, duration alias and standard 16/20/24 sizing', () => {
  assert.equal(manifest['field-duration'], 'timer');
  assert.equal(aliases.duration, 'field-duration');
  assert.equal(getIcon('field-duration').source, 'timer');
  assert.deepEqual(getIcon('duration'), getIcon('field-duration'));
  assert.equal(iconSvg('duration'), iconSvg('field-duration'));
  assert.notEqual(getIcon('field-duration').body, getIcon('field-time').body);
  assert.notEqual(getIcon('field-duration').body, getIcon('waiting').body);
  assert.deepEqual([iconStyle.small, iconStyle.default, iconStyle.large], [16, 20, 24]);
  const svg = iconSvg('field-duration');
  assert.ok(svg.includes('viewBox="0 0 24 24"'));
  assert.ok(svg.includes('width="20" height="20"'));
  assert.ok(svg.includes('data-cedar-icon="field-duration"'));
});

test('Boolean uses the shared Toggle left glyph and stays distinct from Checkbox and Radio', () => {
  assert.equal(manifest['field-boolean'], 'toggle-left');
  assert.equal(aliases.boolean, 'field-boolean');
  assert.equal(getIcon('boolean').source, 'toggle-left');
  assert.equal(iconSvg('boolean'), iconSvg('field-boolean'));
  for (const name of ['field-checkbox', 'field-radio']) assert.notEqual(getIcon('boolean').body, getIcon(name).body);
});
