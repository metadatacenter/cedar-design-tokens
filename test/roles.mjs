// Reading the compiled recipes. Every shared role a recipe reads carries its compiled token as the
// fallback, so the assertions about which role a recipe reads drop the ones that match the token.
import { readFileSync } from 'node:fs';
import * as sass from 'sass';

export const tokens = new Map(
  [...readFileSync('dist/custom-properties.css', 'utf8').matchAll(/(--cedar-[\w-]+)\s*:\s*([^;]+);/g)].map(
    ([, name, value]) => [name, value.trim()],
  ),
);

export const compiled = (source) => sass.compileString(source, { loadPaths: ['scss'] }).css;

// A fallback that differs from its token stays in the text, where the assertion then finds it.
// Interpolating a font stack drops the quotes around its families, which CSS reads the same way.
// Sass keeps a custom property's line breaks, so a wrapped read is joined first.
export function rolesOf(css) {
  css = css.replace(/var\(\s+(--cedar-[\w-]+),\s+([^\n]*?)\s*\n\s*\)/g, 'var($1, $2)');
  for (const [name, value] of tokens)
    for (const written of new Set([value, value.replaceAll('"', '')]))
      css = css.replaceAll(`var(${name}, ${written})`, `var(${name})`);
  return css;
}

// The shared roles read without a fallback, which draw nothing where a root declares no tokens.
export const bareRoles = (css) =>
  [...css.matchAll(/var\((--cedar-[\w-]+)\)/g)].map(([, name]) => name).filter((name) => tokens.has(name));
