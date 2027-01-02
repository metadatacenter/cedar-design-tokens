#!/usr/bin/env python3
"""Offline design-token adoption report. Python stdlib only; also used by cedarcli/CI."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from check_icons import scan as icon_findings
from style_sources import sources, style_properties
from check_spellcheck import findings as spellcheck_findings
from check_native_choices import findings as native_choice_findings
from check_focus_states import findings as focus_findings
from check_shadow_roots import findings as shadow_root_findings
from check_surfaces import findings as surface_findings, sync as sync_surfaces, markdown as surface_markdown, load as load_surfaces
from check_accessibility_exceptions import findings as accessibility_findings

PACKAGE = '@org.metadatacenter/cedar-design-tokens'
BASELINE = '.design-tokens-baseline.json'
REPOS = ('cedar-embeddable-editor', 'cedar-embeddable-designer',
         'cedar-embeddable-value-constraint-designer', 'cedar-workspace', 'cedar-openview',
         'cedar-monitoring', 'cedar-bridging', 'cedar-template-designer',
         'mcp/cedar-cee-mcp')
# A consumer without npm vendors the package's compiled stylesheets beside this manifest, which
# names the version they came from and the SHA-256 digest of each file.
VENDORED = 'vendor/cedar-design-tokens/manifest.json'
EXCLUDED = {'node_modules', 'bower_components', 'vendor', 'dist', 'dist-bundle',
            'assets', 'fixtures', '__tests__'}
COMMENT = re.compile(r'/\*.*?\*/|(?m:^[ \t]*//[^\n]*)', re.S)
DECL = re.compile(r'(?:^|[;{}])\s*([\w$-]+)\s*:\s*([^;{}]+)', re.M)
COLOR = re.compile(r'#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color)\s*\(|(?<![\w$@.-])(?:white|black|red|blue|gray|grey|orange|yellow|green|teal|purple|pink|hotpink)(?![\w-])', re.I)
# CSS named colours, including aliases; transparent/currentColor are semantic, not palette values.
NAMED_COLORS = set('aliceblue antiquewhite aqua aquamarine azure beige bisque black blanchedalmond blue blueviolet brown burlywood cadetblue chartreuse chocolate coral cornflowerblue cornsilk crimson cyan darkblue darkcyan darkgoldenrod darkgray darkgrey darkgreen darkkhaki darkmagenta darkolivegreen darkorange darkorchid darkred darksalmon darkseagreen darkslateblue darkslategray darkslategrey darkturquoise darkviolet deeppink deepskyblue dimgray dimgrey dodgerblue firebrick floralwhite forestgreen fuchsia gainsboro ghostwhite gold goldenrod gray grey green greenyellow honeydew hotpink indianred indigo ivory khaki lavender lavenderblush lawngreen lemonchiffon lightblue lightcoral lightcyan lightgoldenrodyellow lightgray lightgrey lightgreen lightpink lightsalmon lightseagreen lightskyblue lightslategray lightslategrey lightsteelblue lightyellow lime limegreen linen magenta maroon mediumaquamarine mediumblue mediumorchid mediumpurple mediumseagreen mediumslateblue mediumspringgreen mediumturquoise mediumvioletred midnightblue mintcream mistyrose moccasin navajowhite navy oldlace olive olivedrab orange orangered orchid palegoldenrod palegreen paleturquoise palevioletred papayawhip peachpuff peru pink plum powderblue purple rebeccapurple red rosybrown royalblue saddlebrown salmon sandybrown seagreen seashell sienna silver skyblue slateblue slategray slategrey snow springgreen steelblue tan teal thistle tomato turquoise violet wheat white whitesmoke yellow yellowgreen'.split())
NAMED_COLOR = re.compile(r'(?<![\w$@.-])(?:' + '|'.join(sorted(NAMED_COLORS)) + r')(?![\w-])', re.I)
DIMENSION = re.compile(r'(?<![\w.-])(?:\d*\.)?\d+(?:px|rem|em)\b')
# Policy 3 also reads a negative length, which policy 2 skipped: `margin-top: -48px` is a literal too.
SIGNED_DIMENSION = re.compile(r'(?<![\w.])-?(?:\d*\.)?\d+(?:px|rem|em)\b')
POLICIES = (1, 2, 3, 4)
LATEST_POLICY = POLICIES[-1]
EXACT_VERSION = re.compile(r'\d+\.\d+\.\d+(?:-[\w.-]+)?(?:\+[\w.-]+)?')
TOKEN_LITERALS = dict(re.findall(r'^\$([\w-]+):\s*([^;]+);',
                                (Path(__file__).resolve().parents[1] / 'scss/_tokens.scss').read_text(), re.M))


def literal_typography(prop, value, policy=2):
    # Remove references, retaining var() fallbacks so literal defaults still gate.
    def compatibility(match):
        name, fallback = match.groups()
        canonical = TOKEN_LITERALS.get(name)
        return '' if canonical and ' '.join(fallback.split()) == ' '.join(canonical.split()) else match[0]
    value = re.sub(r'var\(\s*--cedar-([\w-]+)\s*,\s*([^()]+)\)', compatibility, value)
    inspected = re.sub(r'var\(\s*--[\w-]+\s*\)', '', value)
    inspected = re.sub(r'var\(\s*--[\w-]+\s*,', '(', inspected)
    inspected = re.sub(r'(?:[\w-]+\.)?\$[\w-]+|@[\w-]+', '', inspected)
    if re.search(r'(?<![\w.-])(?:\d*\.)?\d+(?:[a-z%]+)?' if policy < 3 else r'(?<![\w.])-?(?:\d*\.)?\d+(?:[a-z%]+)?', inspected, re.I):
        return True
    if prop in ('font-weight', 'font-size', 'font-stretch'):
        return bool(re.search(r'\b(?:bold|bolder|lighter|small|medium|large|larger|smaller|condensed|expanded)\b', inspected))
    if prop in ('font', 'font-family'):
        inspected = re.sub(r'!important|\b(?:inherit|initial|unset|revert|revert-layer|normal)\b', '', inspected)
        return bool(re.search(r'[a-zA-Z]', inspected))
    return False


# Material's system and component tokens, set as custom properties on a theme or a host.
MATERIAL_INPUT = re.compile(r'--(?:mat|mdc)-[\w-]+')


def material_input_rule(prop, value, policy):
    """Policy 4: a Material input carries a type size, line height, weight, tracking, font family,
    corner or control height like any declaration, and the same literal rules apply to it."""
    plain = re.sub(r'\s*!important$', '', value, flags=re.I)
    if prop.endswith('-size') and not re.search(r'-(?:icon|state-layer|handle|track|touch-target|indicator)-size$', prop):
        return 'typography' if literal_typography('font-size', plain, policy) else None
    for suffix, typography in (('line-height', 'line-height'), ('weight', 'font-weight'), ('tracking', 'letter-spacing'), ('font', 'font-family')):
        if prop.endswith('-' + suffix):
            return 'typography' if literal_typography(typography, plain, policy) else None
    if re.search(r'-(?:shape|radius|corner|height)$', prop) and SIGNED_DIMENSION.search(plain):
        return 'geometry'
    return None


def policy_3_rule(prop, value):
    """What policy 3 adds: focus outlines, single corners, opacity, easing, a z-index marked important
    and negative lengths, each of which has a token or is a geometry literal like the rest."""
    plain = re.sub(r'\s*!important$', '', value, flags=re.I).strip()
    if re.fullmatch(r'outline(?:-width|-offset)?|border-(?:top|bottom|start|end)-(?:left|right|start|end)-radius|height|min-height|border-radius|box-shadow|text-shadow', prop) and SIGNED_DIMENSION.search(value):
        return 'geometry'
    if prop == 'z-index' and re.fullmatch(r'-?\d+', plain):
        return 'geometry'
    # Fully hidden and fully shown are states, not values; anything between is the disabled token's job.
    if prop == 'opacity' and re.fullmatch(r'\d*\.?\d+%?', plain) and float(plain.rstrip('%')) not in (0, 1, 100):
        return 'geometry'
    # A constant rotation and a stepped animation carry no design value; a curve or keyword easing does.
    if re.fullmatch(r'(?:transition|animation)(?:-timing-function)?', prop) and re.search(r'\bcubic-bezier\s*\(|(?<![\w-])ease(?:-in|-out|-in-out)?(?![\w-])', plain):
        return 'motion'
    return None


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args], text=True)


def upstream_ref(repo):
    """The revision CI compares a push with: the upstream branch's head, once it holds a baseline."""
    def quiet(*args):
        return subprocess.run(['git', '-C', str(repo), *args], capture_output=True, text=True)
    revision = quiet('rev-parse', '--verify', '--quiet', '@{upstream}')
    if revision.returncode or quiet('cat-file', '-e', f'{revision.stdout.strip()}:{BASELINE}').returncode:
        return None
    return revision.stdout.strip()


def source_files(repo, policy=1, ref=None):
    # Includes new local files but never ignored build products or dependencies.
    names = (git(repo, 'ls-tree', '-rz', '--name-only', ref) if ref else git(repo, 'ls-files', '-z', '--cached', '--others', '--exclude-standard')).split('\0')
    for name in sorted(set(names)):
        path = Path(name)
        parts = path.parts[1:] if path.parts and path.parts[0].endswith('-src') else path.parts
        if (parts and parts[0] in ('src', 'app')
                and (path.suffix in ('.scss', '.css', '.less') or (policy >= 4 and path.suffix == '.sass') or
                     (policy >= 4 and path.suffix in ('.tsx', '.jsx') and '.spec.' not in name) or
                     (policy >= 2 and path.suffix in ('.html', '.ts', '.js', '.mjs') and '.spec.' not in name
                      and (parts[0] == 'src' or package_name(repo) == 'cedar-template-designer')))
                and not EXCLUDED.intersection(path.parts)
                and not path.name.startswith('styles-Material-Icons')
                and (ref or (repo / path).is_file())):
            yield path


def package_name(repo):
    manifest = repo / 'package.json'
    return json.loads(manifest.read_text()).get('name') if manifest.exists() else None


def findings(path, source, policy=1):
    # Preserve newlines so diagnostics retain original source locations.
    clean = COMMENT.sub(lambda m: re.sub(r'[^\n]', ' ', m[0]), source)
    clean = re.sub(r'#\{([^{}]*)\}', lambda m: '  ' + m[1] + ' ', clean)
    clean = re.sub(r'"(?:\\.|[^"\\\n])*"|' + r"'(?:\\.|[^'\\\n])*'",
                   lambda m: re.sub(r'[;{}]', ' ', m[0]), clean)
    for match in DECL.finditer(clean):
        prop, value = match.groups()
        value = ' '.join(value.split())
        # Don't interpret text/URLs as color names (including embedded font payloads).
        inspected = re.sub(r'url\([^)]*\)|[\'"][^\'"]*[\'"]', '', value)
        rule = None
        if prop.lower() == 'resize' and re.sub(r'\s*!important$', '', value, flags=re.I).lower() != 'none':
            rule = 'manual-resize'
        elif prop == 'accent-color' and re.sub(r'\s*!important$', '', value, flags=re.I).strip().lower() in ('auto', 'initial', 'unset', 'revert', 'revert-layer'):
            rule = 'native-choice-reset'
        elif value == 'uninspectable-binding' and not prop.startswith('--'):
            rule = 'dynamic-style'
        elif prop == 'utility-style':
            rule = 'utility-style'
        elif COLOR.search(inspected) or NAMED_COLOR.search(inspected) or (policy >= 3 and re.search(r'\bcolor-mix\s*\(', inspected, re.I)):
            rule = 'color'
        elif prop in ('font', 'font-family', 'font-size', 'font-weight', 'font-stretch', 'line-height', 'letter-spacing'):
            if literal_typography(prop, value, policy):
                rule = 'typography'
        elif re.fullmatch(r'(?:margin|padding)(?:-[\w-]+)?|(?:row-|column-)?gap', prop):
            if (SIGNED_DIMENSION if policy >= 3 else DIMENSION).search(value):
                rule = 'spacing'
            elif re.search(r'\b(?:calc|min|max|clamp)\(|[*/+]|\s-\s', value):
                rule = 'spacing-expression'
            elif re.search(r'(?<![\w.-])(?:\d*\.)?\d+(?:(?:vh|vw|vmin|vmax|ch|ex|cqi|cqw|pt|cm|mm|in)\b|%)', value):
                rule = 'spacing'
        elif prop in ('transition', 'animation', 'transition-duration', 'animation-duration', 'transition-delay', 'animation-delay') and any(float(n) for n in re.findall(r'(?<![\w.-])(\d*\.?\d+)(?:ms|s)\b', value)):
            rule = 'geometry'
        elif prop in ('height', 'min-height', 'border-radius', 'box-shadow', 'text-shadow', 'z-index', 'transition-duration', 'animation-duration') and (DIMENSION.search(value) or (prop == 'z-index' and re.fullmatch(r'-?\d+', value))):
            rule = 'geometry'
        elif policy >= 4 and MATERIAL_INPUT.fullmatch(prop):
            rule = material_input_rule(prop, value, policy)
        elif policy >= 3:
            rule = policy_3_rule(prop, value)
        if rule:
            yield finding(path, clean, match.start(1), rule, prop, value, policy)
    if policy >= 4:
        # A Material override map sets the roles a stylesheet would, as map entries the declaration
        # parser never sees: `mat.form-field-overrides((container-text-size: 13px))`.
        for overrides in re.finditer(r'[\w-]+\.([\w-]+-overrides)\s*\(\s*\(', clean):
            depth, end = 2, overrides.end()
            while end < len(clean) and depth:
                depth += {'(': 1, ')': -1}.get(clean[end], 0)
                end += 1
            body, offset, nesting, entry_start = clean[overrides.end():end - 2], overrides.end(), 0, 0
            for index, char in enumerate(body + ','):
                nesting += {'(': 1, ')': -1}.get(char, 0)
                if char == ',' and nesting == 0:
                    entry = re.match(r'\s*([\w-]+)\s*:\s*(.+?)\s*$', body[entry_start:index], re.S)
                    if entry:
                        value = ' '.join(entry[2].split())
                        rule = material_input_rule('--mat-' + entry[1], value, policy)
                        if rule:
                            yield finding(path, clean, offset + entry_start, rule, f'{overrides[1]}.{entry[1]}', value, policy)
                    entry_start = index + 1


def finding(path, clean, position, rule, prop, value, policy):
    identity = f'{path}|{rule}|{prop}|{value}'
    return {'id': hashlib.sha256(identity.encode()).hexdigest()[:20],
            'file': str(path), 'line': clean.count('\n', 0, position) + 1,
            'rule': rule, 'property': prop, 'value': value,
            'severity': 'gate' if policy >= 2 or rule in ('color', 'typography', 'manual-resize', 'native-choice-reset') else 'advisory'}



PACKAGE_ROOT = Path(__file__).resolve().parents[1]
# The Sass module that defines the tokens. Before the sources moved into `scss/`, it sat at the root,
# where a pin naming an older commit still finds it.
TOKENS = 'scss/_tokens.scss'
FORMER_TOKENS = '_tokens.scss'
RETIRED = json.loads((Path(__file__).parent / 'retired-tokens.json').read_text())
HOSTS = {name.removeprefix('cedar-') for name in json.loads((Path(__file__).parent / 'host-properties.json').read_text())}



# The only host adapter allowed to redirect shared defaults. Names and owning file are exact.
#
# The term picker reads each of its public properties through a private one, `--_cetp-*`, whose
# fallback is CEDAR's value. Declaring the public property on `:host` would set it on the element and
# hide a theme an ancestor declares, so the picker never declares it. Each shared role is re-pointed
# at the private property, and the two derived type steps are private only.
CETP_ROLES = {
    'color-primary': 'color-primary', 'color-on-primary': 'color-on-primary',
    'text-title': 'color-heading', 'text-primary': 'color-text', 'text-muted': 'color-muted',
    'surface-subtle': 'color-surface', 'border-rule': 'color-border',
    'status-warning-text': 'color-warning', 'font-family': 'font-family',
    'font-size': 'font-size', 'font-size-small': 'font-size-small', 'font-size-large': 'font-size-large',
}
CETP_BRIDGE = {shared: 'var(--_cetp-' + host + ')' for shared, host in CETP_ROLES.items()}
# The host contract: the ten properties an embedder may set, read only by the picker's own styles.
CETP_PUBLIC = {'--cetp-' + host for host in CETP_ROLES.values()} - {'--cetp-font-size-small', '--cetp-font-size-large'}


def is_cetp_adapter(repo, path):
    """Whether this is the term picker's own stylesheet, the one file the bridge may live in.

    CEVCD ships the picker. The retired standalone package holds the same stylesheet, and its CI still
    runs this check.
    """
    return (str(path) == 'src/app/cedar-embeddable-term-picker.scss'
            and json.loads((repo / 'package.json').read_text()).get('name')
            in ('cedar-embeddable-value-constraint-designer', 'cedar-embeddable-term-picker'))


CEE_STYLESHEET_BRIDGE = 'src/app/modules/shared/service/adopted-stylesheets.ts'
CEE_STYLESHEET_ADOPTERS = frozenset({
    'src/app/modules/shared/directives/shadow-root-styles.directive.ts',
    'src/app/modules/shared/service/adopted-shared-styles-host.ts',
})


def cee_bridge_allowed(repo, authored, policy):
    """Whether CEE's single constructable-stylesheet helper adopts only already-scanned stylesheets.

    Only `shadow-root-styles.directive.ts` (build-compiled from SCSS) and
    `adopted-shared-styles-host.ts` (Angular compiler component styles) may call
    `tryCreateConstructableStyleSheet`, and the helper itself must hold only its
    empty feature probe plus that single non-literal `replaceSync` wrapper.
    """
    if policy < 4 or package_name(repo) != 'cedar-embeddable-editor':
        return False
    bridge = next(((path, source, snippets) for path, source, snippets in authored if str(path) == CEE_STYLESHEET_BRIDGE), None)
    if bridge is None:
        return False
    bridge_path, bridge_source, bridge_snippets = bridge
    clean_bridge = COMMENT.sub(lambda m: re.sub(r'[^\n]', ' ', m[0]), bridge_source)
    if re.search(r'\.insertRule\s*\(', clean_bridge) or len(re.findall(r'\.replaceSync\s*\(', clean_bridge)) > 2:
        return False
    dynamic_count = sum(1 for snippet in bridge_snippets for r in findings(bridge_path, snippet, policy) if r['rule'] == 'dynamic-style')
    if dynamic_count != 1:
        return False
    for path, source, _ in authored:
        rel = str(path)
        if rel == CEE_STYLESHEET_BRIDGE or not rel.endswith(('.ts', '.js', '.mjs', '.tsx', '.jsx')):
            continue
        clean = COMMENT.sub(lambda m: re.sub(r'[^\n]', ' ', m[0]), source)
        if re.search(r'\btryCreateConstructableStyleSheet\b', clean):
            if rel not in CEE_STYLESHEET_ADOPTERS:
                return False
            if re.search(r'\btryCreateConstructableStyleSheet\s*\(\s*[\'"`]', clean):
                return False
    return True

def token_names(text):
    source = COMMENT.sub('', text)
    return {name for name, value in re.findall(r'^\$([\w-]+):\s*(.)', source, re.M)
            if value != '(' and name != 'font-family-string'}


def shared_tokens():
    """Every scalar of the Sass module, which css/custom-properties.scss emits under its own name."""
    return token_names((PACKAGE_ROOT / TOKENS).read_text())


def known_css_properties():
    return shared_tokens() | HOSTS


def scan_styles(repo, policy=1, ref=None):
    # A nested frontend has no package.json at the root; asking a revision for one is expected to fail quietly.
    yield from native_choice_findings(lambda name: subprocess.check_output(['git', '-C', str(repo), 'show', f'{ref}:{name}'], text=True, stderr=subprocess.DEVNULL)
                                      if ref else (repo / name).read_text())
    tracked = (git(repo, 'ls-tree', '-r', '--name-only', ref) if ref else
               git(repo, 'ls-files', '--cached', '--others', '--exclude-standard')).splitlines()
    if not ref:
        tracked = [name for name in tracked if (repo / name).is_file()]
    read = lambda name: git(repo, 'show', f'{ref}:{name}') if ref else (repo / name).read_text()
    yield from focus_findings(read, tracked)
    yield from shadow_root_findings(read, tracked)
    known = known_css_properties()
    authored = []
    for path in source_files(repo, max(policy, 2), ref):
        source = git(repo, 'show', f'{ref}:{path}') if ref else (repo / path).read_text()
        authored.append((path, source, [re.sub(r'#\{([^{}]*)\}', lambda m: '  ' + m[1] + ' ', COMMENT.sub(lambda m: re.sub(r'[^\n]', ' ', m[0]), snippet))
                                       for snippet in sources(path, source, policy)]))
    # Local aliases remain valid: their declarations are inspected by the same
    # literal-value rules. Framework defaults are not implicit token contracts.
    local = {match[1] for _, _, snippets in authored for snippet in snippets
             for match in DECL.finditer(snippet) if match[1].startswith('--')}
    definitions = {}
    for path, _, snippets in authored:
        for snippet in snippets:
            for match in DECL.finditer(snippet):
                if match[1].startswith('--'):
                    definitions.setdefault(match[1], []).append((path, match[2], snippet[:match.start(1)].count('\n') + 1))
    checked_aliases = set()
    # Resolve local Sass aliases through their actual @use module, never by trusting
    # a namespace spelling such as "tokens". Ambiguous/missing modules fail closed.
    sass_sources = {str(path): source for path, source, _ in authored if path.suffix == '.scss'}
    sass_reference = re.compile(r'(?:(?P<module>[\w-]+)\.)?\$(?P<name>[\w-]+)')
    properties = style_properties(policy)

    def resolve_sass(path, value, visited=frozenset()):
        source = sass_sources.get(str(path), '')
        def resolve(match):
            module, name = match['module'], match['name']
            key = (str(path), module, name)
            if key in visited:
                return 'unresolved-sass-alias'
            owner = path
            if module:
                imports = re.findall(r"@use\s+['\"]([^'\"]+)['\"](?:\s+as\s+([\w-]+))?", source)
                target = next((target for target, alias in imports
                               if (alias or Path(target).name) == module), None)
                if target and target.startswith(PACKAGE + '/'):
                    return match[0]
                candidates = [p for p in sass_sources if target and
                              (Path(p).stem.lstrip('_') == Path(target).name.lstrip('_') or
                               str(Path(p).with_suffix('')).endswith(target))]
                if len(candidates) != 1:
                    return 'unresolved-sass-alias'
                owner = Path(candidates[0])
            definition = re.findall(r'(?:^|[;{}])\s*\$' + re.escape(name) + r'\s*:\s*([^;]+);',
                                   sass_sources.get(str(owner), ''), re.M)
            return resolve_sass(owner, definition[0], visited | {key}) if len(definition) == 1 else 'unresolved-sass-alias'
        return sass_reference.sub(resolve, value)


    def inspect_alias(name, prop, visited):
        if name in visited:
            return
        for path, value, line in definitions.get(name, []):
            key = (str(path), name, prop, value)
            if key in checked_aliases:
                continue
            checked_aliases.add(key)
            # Literal colors are already checked at their declaration. Inspect
            # numeric aliases in the context of the property consuming them.
            if not list(findings(path, f'{{{name}:{value};}}', policy)):
                expanded = resolve_sass(path, value)
                if 'unresolved-sass-alias' in expanded:
                    yield {'id': hashlib.sha256(f'{path}|sass-alias|{prop}|{value}'.encode()).hexdigest()[:20],
                           'file': str(path), 'line': line, 'rule': 'sass-alias',
                           'property': prop, 'value': value, 'severity': 'gate'}
                for row in findings(path, f'{{{prop}:{expanded};}}', policy):
                    row['line'] = line
                    yield row
            for reference in re.findall(r'var\(\s*(--[\w-]+)', value):
                yield from inspect_alias(reference, prop, visited | {name})

    bridge_ok = cee_bridge_allowed(repo, authored, policy)
    for path, source, snippets in authored:
        yield from spellcheck_findings(path, source)
        if policy < 2 and path.suffix in ('.html', '.ts', '.js', '.mjs'):
            continue
        for snippet in snippets:
            for row in findings(path, snippet, policy):
                if bridge_ok and str(path) == CEE_STYLESHEET_BRIDGE and row['rule'] == 'dynamic-style':
                    continue
                yield row
            if policy < 2:
                continue
            for declaration in DECL.finditer(snippet):
                prop, value = declaration.groups()
                if re.fullmatch(properties, prop) and sass_reference.search(value):
                    expanded = resolve_sass(path, value)
                    if expanded != value and not list(findings(path, '{' + prop + ':' + value + ';}', policy)):
                        for row in findings(path, '{' + prop + ':' + expanded + ';}', policy):
                            row['line'] = snippet[:declaration.start(1)].count('\n') + 1
                            yield row
                        if 'unresolved-sass-alias' in expanded:
                            yield {'id': hashlib.sha256(f'{path}|sass-alias|{prop}|{value}'.encode()).hexdigest()[:20],
                                   'file': str(path), 'line': snippet[:declaration.start(1)].count('\n') + 1,
                                   'rule': 'sass-alias', 'property': prop, 'value': value, 'severity': 'gate'}
                if not (prop.startswith('--') or re.fullmatch(properties, prop)):
                    continue
                for match in re.finditer(r'var\(\s*(--[\w-]+)', value):
                    name = match[1]
                    if name in local and not prop.startswith('--'):
                        yield from inspect_alias(name, prop, set())
                    if name.startswith('--cedar-') or name in local:
                        continue
                    if name in CETP_PUBLIC and is_cetp_adapter(repo, path):
                        continue
                    yield {'id': hashlib.sha256(f'{path}|unknown-variable|{name}'.encode()).hexdigest()[:20],
                           'file': str(path), 'line': snippet[:declaration.start(1)].count('\n') + 1,
                           'rule': 'unknown-variable', 'property': prop, 'value': name, 'severity': 'gate'}
        if policy >= 2:
            clean = COMMENT.sub(lambda m: re.sub(r'[^\n]', ' ', m[0]), source)
            for match in re.finditer(r'var\(\s*--cedar-([\w-]+)', clean):
                if match[1] not in known:
                    value = '--cedar-' + match[1]
                    row = {'id': hashlib.sha256(f'{path}|unknown-token|{value}'.encode()).hexdigest()[:20],
                           'file': str(path), 'line': clean[:match.start()].count('\n') + 1,
                           'rule': 'unknown-token', 'property': 'var', 'value': value, 'severity': 'gate'}
                    if match[1] in RETIRED:
                        row['replacement'] = RETIRED[match[1]]
                    yield row
            # A consumer must not give a shared token a local value: no other surface can see it.
            shared = shared_tokens()
            for exported, module in re.findall(r"@use\s+['\"]" + re.escape(PACKAGE) + r"/([\w-]+)['\"](?:\s+as\s+([\w-]+))?", clean):
                alias = module or exported
                for assignment in re.finditer(re.escape(alias) + r'\.\$([\w-]+)\s*:', clean):
                    value = alias + '.$' + assignment[1]
                    yield {'id': hashlib.sha256(f'{path}|token-override|{value}'.encode()).hexdigest()[:20],
                           'file': str(path), 'line': clean[:assignment.start()].count('\n') + 1,
                           'rule': 'token-override', 'property': value, 'value': value, 'severity': 'gate'}
            # Interpolation and @property reach the same names: `#{'--cedar-space-2'}: 6px`,
            # `$n: --cedar-radius; #{$n}: 7px` and `@property --cedar-radius { initial-value: 7px }`.
            names = dict(re.findall(r'(?:^|[;{}\s])\$([\w-]+)\s*:\s*[\'"]?(--cedar-[\w-]+)[\'"]?\s*;', clean))
            uncommented = COMMENT.sub(lambda m: re.sub(r'[^\n]', ' ', m[0]), source)
            indirect = [(m.start(), names[m[1]]) for m in re.finditer(r'#\{\s*\$([\w-]+)\s*\}\s*:', uncommented) if m[1] in names]
            indirect += [(m.start(), m[1]) for m in re.finditer(r'@property\s+(--cedar-[\w-]+)', clean)]
            for position, name in indirect:
                if name[len('--cedar-'):] in shared or name[len('--cedar-'):] in RETIRED:
                    yield {'id': hashlib.sha256(f'{path}|token-override|{name}'.encode()).hexdigest()[:20],
                           'file': str(path), 'line': clean[:position].count('\n') + 1,
                           'rule': 'token-override', 'property': name, 'value': name, 'severity': 'gate'}
            for match in re.finditer(r'(?<![\w-])[\'"]?--cedar-([\w-]+)[\'"]?\s*:\s*([^;{}]*)', '\n'.join(snippets)):
                # A component may re-point a shared role to its own documented host property, as the
                # term picker does with `--cetp-*`, so shared recipes follow what an embedder sets.
                if is_cetp_adapter(repo, path) and CETP_BRIDGE.get(match[1]) == match[2].strip():
                    continue
                if match[1] in shared or match[1] in RETIRED:
                    value = '--cedar-' + match[1]
                    yield {'id': hashlib.sha256(f'{path}|token-override|{value}'.encode()).hexdigest()[:20],
                           'file': str(path), 'line': clean[:match.start()].count('\n') + 1,
                           'rule': 'token-override', 'property': value, 'value': value, 'severity': 'gate'}


# A token read in a recipe: a custom property, whose name an interpolation such as
# `status-#{$tone}-text` may complete, or a variable of the package's own `tokens` module.
RECIPE_READ = re.compile(r'--cedar-((?:[\w-]|#\{[^{}]*\})+)|\btokens\.\$([\w-]+)')
PACKAGE_USE = re.compile(r"@use\s+['\"]" + re.escape(PACKAGE) + r"/([\w-]+)['\"](?:\s+as\s+([\w-]+))?")
SPACING_APPLY = re.compile(r'@include\s+([\w-]+)\.apply\(\s*[^,()]+,\s*([\w-]+)\s*\)')


def braced(text, start):
    """The text from `start` through the brace that closes the first one after it."""
    depth = 0
    for index in range(text.index('{', start), len(text)):
        depth += {'{': 1, '}': -1}.get(text[index], 0)
        if depth == 0:
            return text[start:index + 1]
    raise ValueError('Unbalanced braces')


class Recipes:
    """What each package recipe reads: a mixin, through every mixin it includes; a public module
    variable; a `spacing` recipe; and each compiled stylesheet, by the mixins its source includes.
    `custom-properties.declare` declares every token rather than reading one, so it reads none."""

    def __init__(self):
        self.shared = shared_tokens()
        self.modules = {}
        for path in sorted(PACKAGE_ROOT.glob('scss/_*.scss')):
            module = path.stem.lstrip('_')
            if module not in ('tokens', 'custom-properties'):
                self.modules[module] = COMMENT.sub('', path.read_text())
        self.mixins = {(module, match[1]): braced(text, match.start())
                       for module, text in self.modules.items()
                       for match in re.finditer(r'@mixin\s+([\w-]+)', text)}
        self.variables = {(module, name): value for module, text in self.modules.items()
                          for name, value in re.findall(r'^\$(?!-)([\w-]+)\s*:\s*([^;]+);', text, re.M)}
        spacing = self.modules.get('spacing', '')
        table = spacing[spacing.index('$-recipes:'):] if '$-recipes:' in spacing else ''
        table = table[table.index('(') + 1:] if table else ''
        self.spacing = dict(re.findall(r'^  ([\w-]+):(.*?)(?=^  [\w-]+:|^\);)', table, re.M | re.S))
        self.functions = {(module, match[1]): braced(text, match.start())
                          for module, text in self.modules.items()
                          for match in re.finditer(r'@function\s+([\w-]+)', text)}
        self.sheets = {path.stem: COMMENT.sub('', path.read_text())
                       for path in sorted(PACKAGE_ROOT.glob('css/*.scss')) if path.stem != 'custom-properties'}
        self.stylesheets = {name: self.source(text, None) for name, text in self.sheets.items()}

    def names(self, text):
        found = set()
        for written, variable in RECIPE_READ.findall(text):
            pattern = re.compile(r'[\w-]+'.join(map(re.escape, re.split(r'#\{[^{}]*\}', written or variable))))
            found.update(token for token in self.shared if pattern.fullmatch(token))
        return found

    def mixin(self, module, name, seen=frozenset()):
        if (module, name) in seen or (module, name) not in self.mixins:
            return set()
        return self.source(self.mixins[module, name], module, seen | {(module, name)})

    def aliases(self, text, module=None):
        """The package modules a stylesheet in the package, or a recipe of `module`, may name."""
        aliases = {Path(target).name.lstrip('_'): Path(target).name.lstrip('_')
                   for target in re.findall(r"@use\s+['\"](?!sass:)([^'\"]+)['\"]", text)}
        aliases.update({alias: Path(target).name.lstrip('_')
                        for target, alias in re.findall(r"@use\s+['\"](?!sass:)([^'\"]+)['\"]\s+as\s+([\w-]+)", text)})
        if module:
            aliases.update({Path(target).name.lstrip('_'): Path(target).name.lstrip('_')
                            for target in re.findall(r"@use\s+['\"](?!sass:)([^'\"]+)['\"]", self.modules.get(module, ''))})
        return aliases

    def source(self, text, module, seen=frozenset()):
        """What a stylesheet in the package reads; `module` names the module a bare include resolves in."""
        return self.names(text) | self.resolve(text, self.aliases(text, module), module, seen)

    def resolve(self, text, aliases, module=None, seen=frozenset()):
        """Tokens read through the recipes `text` selects, given the modules its aliases name."""
        found = set()
        for alias, name in re.findall(r'@include\s+(?:([\w-]+)\.)?([\w-]+)', text):
            target = aliases.get(alias) if alias else module
            if target == 'spacing' and name == 'apply':
                continue
            if target:
                found |= self.mixin(target, name, seen)
        for alias, recipe in SPACING_APPLY.findall(text):
            if aliases.get(alias) == 'spacing':
                found |= self.names(self.spacing.get(recipe, ''))
        for alias, name in re.findall(r'\b([\w-]+)\.\$([\w-]+)', text):
            if aliases.get(alias) in self.modules:
                found |= self.names(self.variables.get((aliases[alias], name), ''))
        return found

    def consumer(self, text):
        """What a consumer's source reads: tokens it names, the recipes it includes from the package
        and the compiled stylesheets it imports, links or stages."""
        found = {name for name in re.findall(r'--cedar-([\w-]+)', text) + re.findall(r'\b[\w-]+\.\$([\w-]+)', text)
                 if name in self.shared}
        aliases = {alias or module: module for module, alias in PACKAGE_USE.findall(text)}
        found |= self.resolve(text, aliases)
        for name, reads in self.stylesheets.items():
            if re.search(r'(?<![\w-])' + re.escape(name) + r'\.css\b', text):
                found |= reads
        return found

    def selected(self, text, aliases, module=None):
        """The recipes `text` names itself, as (kind, name) pairs with the module in the name."""
        found = set()
        for kind, table, pattern in (('mixins', self.mixins, r'@include\s+(?:([\w-]+)\.)?([\w-]+)'),
                                     ('functions', self.functions, r'(?<![\w.$-])(?:([\w-]+)\.)?([\w-]+)\(')):
            for alias, name in re.findall(pattern, text):
                target = aliases.get(alias) if alias else module
                if (target, name) in table:
                    found.add((kind, f'{target}.{name}'))
        for alias, recipe in SPACING_APPLY.findall(text):
            if aliases.get(alias) == 'spacing' and recipe in self.spacing:
                found.add(('spacingRecipes', recipe))
        for alias, name in re.findall(r'(?:\b([\w-]+)\.)?\$([\w-]+)', text):
            if (aliases.get(alias) if alias else module) == 'spacing' and ('spacing', name) in self.variables:
                found.add(('spacingVariables', name))
        return found

    def definition(self, kind, name):
        """The source of a recipe and the module it is written in."""
        if kind in ('mixins', 'functions'):
            module, _, local = name.partition('.')
            return (self.mixins if kind == 'mixins' else self.functions)[module, local], module
        return (self.spacing[name] if kind == 'spacingRecipes' else self.variables['spacing', name]), 'spacing'

    def recipes(self, text):
        """Every recipe a consumer's source reads: those it names, those behind each compiled stylesheet
        it uses, and those each of these reads in turn."""
        pending = self.selected(text, {alias or module: module for module, alias in PACKAGE_USE.findall(text)})
        for name, sheet in self.sheets.items():
            if re.search(r'(?<![\w-])' + re.escape(name) + r'\.css\b', text):
                pending |= self.selected(sheet, self.aliases(sheet))
        found = set()
        while pending:
            entry = pending.pop()
            if entry not in found:
                found.add(entry)
                body, module = self.definition(*entry)
                pending |= self.selected(body, self.aliases(body, module), module) - found
        return found


RECIPE_KINDS = {'mixins': 'mixins', 'functions': 'functions', 'spacingRecipes': 'spacing recipes',
                'spacingVariables': 'spacing variables'}


def single_consumer_recipes(root):
    """The public mixins, functions, spacing recipes and spacing variables that exactly one consumer
    reads, directly or through another recipe; None unless every consumer is checked out. This is a
    report and never a failure: a recipe may be shared for its rule rather than for its readers."""
    if not all((root / name).exists() for name in REPOS):
        return None
    recipes = Recipes()
    readers = {}
    for name in REPOS:
        reads = set()
        for path in source_files(root / name, LATEST_POLICY):
            reads |= recipes.recipes(COMMENT.sub('', (root / name / path).read_text()))
        for entry in reads:
            readers.setdefault(entry, []).append(name)
    return {kind: {name: names[0] for (found, name), names in sorted(readers.items())
                   if found == kind and len(names) == 1 and not name.rpartition('.')[2].startswith('-')}
            for kind in RECIPE_KINDS}


def token_readers(root):
    """The consumers that read each shared token, directly or through a package recipe; None unless
    every consumer is checked out. A token belongs in the vocabulary only when two of them read it."""
    if not all((root / name).exists() for name in REPOS):
        return None
    recipes = Recipes()
    readers = {token: [] for token in sorted(recipes.shared)}
    for name in REPOS:
        repo = root / name
        reads = set()
        for path in source_files(repo, LATEST_POLICY):
            reads |= recipes.consumer(COMMENT.sub('', (repo / path).read_text()))
        for token in sorted(reads):
            readers[token].append(name)
    return readers


def unused_spacing(root):
    """Spacing recipes and public spacing variables no consumer or sibling package module reads;
    (None, None) unless every consumer is checked out."""
    if not all((root / name).exists() for name in REPOS):
        return None, None
    recipes = Recipes()
    used_recipes, used_vars = set(), set()
    # A public spacing variable or recipe read by another package module stays public.
    for mod, text in recipes.modules.items():
        if mod == 'spacing':
            continue
        aliases = {Path(t).name.lstrip('_'): Path(t).name.lstrip('_')
                   for t in re.findall(r"@use\s+['\"](?!sass:)([^'\"]+)['\"]", text)}
        aliases.update({a: Path(t).name.lstrip('_')
                        for t, a in re.findall(r"@use\s+['\"](?!sass:)([^'\"]+)['\"]\s+as\s+([\w-]+)", text)})
        for alias, recipe in SPACING_APPLY.findall(text):
            if aliases.get(alias) == 'spacing':
                used_recipes.add(recipe)
        for alias, var in re.findall(r'\b([\w-]+)\.\$([\w-]+)', text):
            if aliases.get(alias) == 'spacing':
                used_vars.add(var)
    for name in REPOS:
        repo = root / name
        for path in source_files(repo, LATEST_POLICY):
            text = COMMENT.sub('', (repo / path).read_text())
            aliases = {alias or module: module for module, alias in PACKAGE_USE.findall(text)}
            for alias, recipe in SPACING_APPLY.findall(text):
                if aliases.get(alias) == 'spacing':
                    used_recipes.add(recipe)
            for alias, var in re.findall(r'\b([\w-]+)\.\$([\w-]+)', text):
                if aliases.get(alias) == 'spacing':
                    used_vars.add(var)
    dead_recipes = sorted(set(recipes.spacing) - used_recipes)
    dead_vars = sorted({name for mod, name in recipes.variables if mod == 'spacing'} - used_vars)
    return dead_recipes, dead_vars


def upgrade_policy(repo):
    """Move a baseline to the next policy, recording only debt already committed at HEAD, never working edits."""
    baseline, exists = read_baseline(repo)
    if not exists or baseline.get('policy', 1) >= LATEST_POLICY:
        raise ValueError(f'Upgrade requires an existing baseline below policy {LATEST_POLICY}')
    if git(repo, 'status', '--porcelain').strip():
        raise ValueError('Commit or isolate changes before upgrading the style policy')
    target = baseline.get('policy', 1) + 1
    rows = list(scan_styles(repo, target))
    baseline['policy'] = target
    # Sorted like an initialized or pruned baseline, so a move between policies diffs as additions.
    baseline['findings'] = {row['id']: dict({k: row[k] for k in ('file', 'rule', 'property', 'value')},
                                         count=sum(r['id'] == row['id'] for r in rows))
                            for row in sorted(rows, key=lambda r: r['id']) if row['rule'] != 'unknown-token'}
    (repo / BASELINE).write_text(json.dumps(baseline, indent=2) + '\n')

def read_baseline(repo, ref=None):
    if ref:
        try:
            raw = git(repo, 'show', f'{ref}:{BASELINE}')
        except subprocess.CalledProcessError:
            raise ValueError(f'{BASELINE} missing at {ref}; bootstrap the baseline before enabling CI')
    else:
        path = repo / BASELINE
        if not path.exists():
            return {'schema': 1, 'findings': {}, 'exceptions': {}}, False
        raw = path.read_text()
    data = json.loads(raw)
    if not isinstance(data, dict) or data.get('schema') != 1 or not isinstance(data.get('findings'), dict):
        raise ValueError('Invalid adoption baseline schema')
    if not isinstance(data.get('exceptions', {}), dict):
        raise ValueError('Invalid exception map')
    for key, item in data['findings'].items():
        if not isinstance(item, dict) or type(item.get('count')) is not int or item['count'] < 0:
            raise ValueError(f'Invalid count for {key}')
    for key, reason in data.get('exceptions', {}).items():
        if not isinstance(reason, str) or len(reason.strip()) < 12:
            raise ValueError(f'Exception {key} needs a specific written reason')
    return data, True


def published_version():
    """The development version the token checkout's head publishes under, as `cedarcli publish
    components` names it: the carried base, the UTC date of the head commit and its first eight
    digits. A checkout that is not a Git repository is named by its package.json alone."""
    carried = json.loads((PACKAGE_ROOT / 'package.json').read_text())['version']
    base = re.match(r'\d+\.\d+\.\d+', carried)
    try:
        head = subprocess.run(['git', '-C', str(PACKAGE_ROOT), 'rev-parse', '--short=8', '--verify', 'HEAD'],
                              capture_output=True, text=True, check=True).stdout.strip()
        date = subprocess.run(['git', '-C', str(PACKAGE_ROOT), 'show', '-s', '--format=%cd', '--date=format:%Y%m%d', 'HEAD'],
                              capture_output=True, text=True, check=True, env={'TZ': 'UTC', 'PATH': os.environ.get('PATH', '')}).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return carried
    return f'{base[0]}-dev.{date}.{head}' if base else carried


# A development version names the commit it was built from: `-dev.<date>.<sha>` from a repository's
# own publishing, `-dev.<timestamp>.g<sha>[.t<n>]` from a train.
PIN_COMMIT = re.compile(r'-dev\.\d{8,14}\.g?([0-9a-f]{7,40})(?:\.t\d+)?$')


def pinned_tokens(pin):
    """The commit a pin names and the shared tokens the package held there; (None, None) when the
    version names no commit, (commit, None) when this checkout does not have it."""
    match = PIN_COMMIT.search(pin or '')
    if not match:
        return None, None
    for path in (TOKENS, FORMER_TOKENS):
        found = subprocess.run(['git', '-C', str(PACKAGE_ROOT), 'show', f'{match[1]}:{path}'],
                               capture_output=True, text=True)
        if not found.returncode:
            return match[1], token_names(found.stdout)
    return match[1], None


# The package sources a consumer compiles or embeds. A change to one alters the CSS, icons or
# fonts a build makes from the package even when every token keeps its name.
STYLE_SOURCES = ('scss', 'css', 'icons', 'tools/build-fonts.mjs', 'tools/build-icons.mjs')


def pinned_style_changes(pin_commit):
    """The style sources that changed between the commit a pin names and the checkout's head."""
    changed = subprocess.run(['git', '-C', str(PACKAGE_ROOT), 'diff', '--name-only', pin_commit, 'HEAD', '--',
                              *STYLE_SOURCES], capture_output=True, text=True)
    return sorted(filter(None, changed.stdout.splitlines())) if not changed.returncode else []


def dependency(repo):
    """The token version a consumer pins and the version its lock records. An npm consumer pins in
    package.json and locks in package-lock.json. A consumer without npm pins in its vendored copy's
    manifest, and that copy locks the version only while every file matches its recorded digest and
    the custom properties it declares are the token set at the commit the version names."""
    nested = sorted(repo.glob('*-src/package.json'))
    if len(nested) > 1:
        raise ValueError('Multiple frontend manifests; select an unambiguous consumer')
    package_root = nested[0].parent if nested else repo
    if not (package_root / 'package.json').exists():
        manifests = sorted(path for path in repo.glob('src/**/' + VENDORED) if 'target' not in path.parts)
        if len(manifests) > 1:
            raise ValueError('Multiple vendored token manifests; keep one copy')
        if not manifests:
            raise ValueError(f'No package.json and no {VENDORED}; the consumer pins no token version')
        manifest = json.loads(manifests[0].read_text())
        if manifest.get('package') != PACKAGE or not isinstance(manifest.get('files'), dict) or not manifest['files']:
            raise ValueError(f'{manifests[0].relative_to(repo)} must name {PACKAGE} and the files it vendors')
        pin = manifest.get('version')
        intact = all((manifests[0].parent / name).is_file() and Path(name).name == name and
                     hashlib.sha256((manifests[0].parent / name).read_bytes()).hexdigest() == digest
                     for name, digest in manifest['files'].items())
        properties = manifests[0].parent / 'custom-properties.css'
        _, pinned = pinned_tokens(pin)
        if intact and pinned is not None and properties.is_file():
            intact = set(re.findall(r'--cedar-([\w-]+)\s*:', properties.read_text())) == pinned
        return pin, pin if intact else None
    package = json.loads((package_root / 'package.json').read_text())
    pin = next((package.get(section, {}).get(PACKAGE) for section in
                ('dependencies', 'devDependencies', 'peerDependencies') if PACKAGE in package.get(section, {})), None)
    lockpath = package_root / 'package-lock.json'
    locked = None
    if lockpath.exists():
        lock = json.loads(lockpath.read_text())
        locked = lock.get('packages', {}).get('node_modules/' + PACKAGE, {}).get('version')
        locked = locked or lock.get('dependencies', {}).get(PACKAGE, {}).get('version')
    return pin, locked


def report(repo, expected, ref=None, initialize=False, prune=False, source_dependency=False):
    baseline, exists = read_baseline(repo, ref)
    current, _ = read_baseline(repo)
    policy = current.get('policy', 1)
    if ref and policy < baseline.get('policy', 1):
        raise ValueError('Style policy cannot be downgraded')
    if policy not in POLICIES:
        raise ValueError('Unknown style policy')
    if ref and policy > baseline.get('policy', 1):
        # Only pre-existing source at the trusted base may receive migration allowances.
        historical = list(scan_styles(repo, policy, ref))
        baseline['findings'] = {row['id']: dict(row, count=sum(r['id'] == row['id'] for r in historical))
                                for row in historical if row['rule'] != 'unknown-token'}
    if ref:
        for key, item in current['findings'].items():
            if item['count'] > baseline['findings'].get(key, {}).get('count', 0):
                raise ValueError(f'Baseline allowance increased: {key}')
        if current.get('exceptions', {}) != baseline.get('exceptions', {}):
            raise ValueError('Feature changes cannot add or alter style exceptions; use shared semantic roles')
    rows = list(scan_styles(repo, policy))
    counts = Counter(row['id'] for row in rows)
    if initialize or prune:
        if initialize and exists:
            raise ValueError('Baseline already exists; initialization never overwrites it')
        if prune and not exists:
            raise ValueError('Cannot prune a missing baseline')
        grouped = {row['id']: {k: row[k] for k in ('file', 'rule', 'property', 'value')} for row in rows}
        baseline['findings'] = {
            key: dict(grouped[key], count=count if initialize else min(count, baseline['findings'][key]['count']))
            for key, count in sorted(counts.items()) if initialize or key in baseline['findings']}
        (repo / BASELINE).write_text(json.dumps(baseline, indent=2) + '\n')
        exists = True
    remaining = Counter({key: item['count'] for key, item in baseline['findings'].items()})
    for row in rows:
        key = row['id']
        row['status'] = ('new' if row['rule'] in ('sass-alias', 'spacing-expression', 'unknown-token', 'token-override', 'unknown-variable', 'manual-resize', 'spellcheck', 'native-choice-coverage', 'native-choice-reset') else 'exception' if key in baseline.get('exceptions', {}) and remaining[key] > 0 else
                         'existing' if remaining[key] > 0 else 'new')
        remaining[key] -= 1
    pin, locked = dependency(repo)
    if source_dependency and not ((repo / 'package.json').is_file() or list(repo.glob('*-src/package.json'))):
        raise ValueError('A vendored token copy cannot resolve a reactor package; verify its recorded bytes')
    dependency_valid = bool(isinstance(pin, str) and EXACT_VERSION.fullmatch(pin) and pin == locked)
    # A pinned package that lacks a token this repository reads leaves a custom property unset, which
    # no build reports: the declaration silently falls back.
    pin_commit, pinned = pinned_tokens(pin)
    used = set()
    for path in source_files(repo, max(policy, 2)):
        text = COMMENT.sub('', (repo / path).read_text())
        used.update(re.findall(r'var\(\s*--cedar-([\w-]+)', text))
        used.update(re.findall(r'\btokens\.\$([\w-]+)', text))
    missing = sorted((used & shared_tokens()) - pinned) if pinned is not None else []
    # A pin behind the checkout builds the styles its own commit held. Local builds compile the
    # checkout instead, so a consumer that depends on a later value passes them and fails only in CI.
    stale_styles = pinned_style_changes(pin_commit) if pin_commit and pinned is not None and pin != expected else []
    if not pin:
        version_status = 'not adopted'
    elif pin != locked:
        version_status = 'differs from lock'
    elif pin == expected:
        version_status = 'matches checkout'
    elif pin_commit and pinned is None:
        version_status = f'names commit {pin_commit}, which the token checkout does not have; fetch it'
    elif pin_commit:
        behind = subprocess.run(['git', '-C', str(PACKAGE_ROOT), 'rev-list', '--count', f'{pin_commit}..HEAD'],
                                capture_output=True, text=True).stdout.strip()
        version_status = f'{behind} token commits behind checkout' if behind not in ('', '0') else 'differs from checkout'
    else:
        version_status = 'names no commit'
    # The working tree's own baseline may not keep allowances its code no longer needs, or a later
    # change could reintroduce the literal under them.
    stale = sum(max(0, item['count'] - counts[key]) for key, item in current['findings'].items()) if not (initialize or prune) else 0
    surface_registry = load_surfaces(repo) if (repo / '.ui-surfaces.json').exists() else None
    surface_counts = None
    if surface_registry:
        surfaces = surface_registry['surfaces']
        contract_debt = sum(len(s.get('debt', {})) for s in surfaces)
        scale_debt = sum(len(s.get('scaleDebt', [])) for s in surfaces)
        surface_counts = {'registered': len(surfaces),
                          'contracts': sum(bool(s.get('contract')) for s in surfaces),
                          'debt': contract_debt + scale_debt,
                          'contractDebt': contract_debt, 'scaleDebt': scale_debt}
    return {'surfaces': surface_counts, 'repo': repo.name, 'policy': policy, 'base': ref, 'baseline': exists, 'pin': pin, 'locked': locked,
            'dependencyValid': dependency_valid,
            'dependencySource': 'reactor' if source_dependency else 'registry',
            'expected': expected, 'versionStatus': version_status, 'pinCommit': pin_commit,
            'pinMissingTokens': missing, 'pinStaleStyles': stale_styles,
            'pinUnknown': bool(pin_commit and pinned is None), 'staleAllowances': stale,
            'files': len(list(source_files(repo, policy))), 'findings': rows + list(icon_findings(repo)) + list(surface_findings(repo, ref))
            + list(accessibility_findings(repo, ref)),
            'resolved': sum(max(0, item['count'] - counts[key]) for key, item in baseline['findings'].items())}


def dependency_failed(result):
    # Declaration/lock consistency is still required. A source build gets the current vocabulary
    # from the producer; unknown tokens remain style failures. Registry CI checks the old package.
    return (not result['dependencyValid'] or
            (result.get('dependencySource') != 'reactor' and
             (bool(result['pinMissingTokens']) or bool(result.get('pinStaleStyles')) or result['pinUnknown'])))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument('--repo', action='append', help='Repository path under root, such as cedar-workspace or mcp/cedar-cee-mcp; repeatable')
    parser.add_argument('--source-consumer', action='append', default=[],
                        help='Reactor consumer supplied with the local token package; keeps style gates and reports registry pins separately')
    parser.add_argument('--sync-surfaces', action='store_true', help='Refresh generated browser contracts from the central implementation')
    parser.add_argument('--surface-inventory', type=Path, help='Generate the maintained Markdown surface hierarchy (requires all registered repositories)')
    parser.add_argument('--strict', action='store_true', help='Fail on new policy violations, missing baselines or invalid dependency pins')
    parser.add_argument('--json', action='store_true', help='Machine-readable report')
    parser.add_argument('--all', action='store_true', help='Show existing findings as well as new ones')
    parser.add_argument('--baseline-ref', help='Read baseline/exceptions from a trusted Git revision (CI PR base); defaults to the upstream branch')
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--upgrade-policy', action='store_true', help='Record existing committed debt and enable complete style gates')
    action.add_argument('--init-baseline', action='store_true', help='Create a baseline once; never replace one')
    action.add_argument('--prune-baseline', action='store_true', help='Remove resolved debt; never increase allowances')
    args = parser.parse_args(argv)
    if args.baseline_ref and (args.init_baseline or args.prune_baseline):
        parser.error('Cannot write a baseline while comparing to a revision')
    expected = published_version()
    reports, errors = [], []
    for name in args.repo or REPOS:
        if Path(name).is_absolute() or not Path(name).parts or any(part in ('.', '..') for part in Path(name).parts):
            parser.error('--repo must be a repository path under root')
        repo = args.root / name
        if not repo.exists() and not args.repo:
            continue
        try:
            if args.sync_surfaces:
                sync_surfaces(repo)
            if args.upgrade_policy:
                upgrade_policy(repo)
            # A run that writes a baseline reads the working tree; any other run compares with the
            # revision CI would, so a refusal CI would give a push appears before the push.
            ref = args.baseline_ref
            if ref is None and not (args.upgrade_policy or args.init_baseline or args.prune_baseline):
                ref = upstream_ref(repo)
            reports.append(report(repo, expected, ref, args.init_baseline, args.prune_baseline,
                                  source_dependency=name in args.source_consumer))
        except (OSError, ValueError, subprocess.CalledProcessError) as error:
            errors.append(f'{name}: {error}')
    if not reports and not errors:
        errors.append('No frontend repositories found')
    if args.surface_inventory:
        try:
            inventory = surface_markdown(args.root)
            args.surface_inventory.write_text(inventory)
        except (OSError, ValueError, KeyError) as error:
            errors.append(f'Surface inventory: {error}')
    readers = token_readers(args.root) if not args.repo else None
    unused = [token for token, names in readers.items() if not names] if readers is not None else None
    single = {token: names[0] for token, names in readers.items() if len(names) == 1} if readers is not None else None
    dead_recipes, dead_vars = unused_spacing(args.root) if not args.repo else (None, None)
    lone = single_consumer_recipes(args.root) if not args.repo else None
    output = {'schema': 1, 'reports': reports, 'errors': errors, 'unusedTokens': unused, 'singleReaderTokens': single,
              'unusedSpacingRecipes': dead_recipes, 'unusedSpacingVariables': dead_vars, 'singleConsumerRecipes': lone}
    if args.json:
        print(json.dumps(output, indent=2))
    else:
        print('Design-token adoption (policy 2 gates embedded styles, utilities, spacing and geometry; policy 3 adds outlines, opacity, easing and negative lengths; policy 4 adds Material inputs and template bypasses)')
        for result in reports:
            rows = result['findings']
            new = sum(r['status'] == 'new' and r['severity'] == 'gate' for r in rows)
            old = sum(r['status'] == 'existing' and r['severity'] == 'gate' for r in rows)
            advisory = sum(r['severity'] == 'advisory' for r in rows)
            print(f"{result['repo']} (policy {result['policy']}): {new} new / {old} existing gated; {advisory} advisory; {result['resolved']} resolved")
            if result['dependencySource'] == 'reactor':
                print('  tokens: current local source supplied by reactor; package build and runtime checks follow')
                print(f"  registry metadata: {result['pin'] or 'none'}; lock: {result['locked'] or 'none'}; {result['versionStatus']}")
            else:
                print(f"  tokens: {result['pin'] or 'none'}; lock: {result['locked'] or 'none'}; {result['versionStatus']}")
            if result['base']:
                print(f"  compared with {result['base'][:12]}")
            if result.get('surfaces'):
                coverage = result['surfaces']
                print(f"  surfaces: {coverage['registered']} inventory entries / {coverage['contracts']} rendered contracts / "
                      f"{coverage['debt']} existing differences ({coverage['contractDebt']} contract / "
                      f"{coverage['scaleDebt']} scale); browser execution is a separate gate")
            recorded = [row for row in rows if row['rule'] == 'accessibility-exception']
            if recorded:
                added = sum(row['status'] == 'new' for row in recorded)
                print(f"  accessibility exceptions: {len(recorded)} recorded, {added} new; a new one fails --strict")
            if not result['baseline']:
                print('  MISSING baseline; review findings before --init-baseline')
            if not result['dependencyValid']:
                print('  INVALID token dependency; use an exact version with a matching lockfile')
            if result['pinMissingTokens']:
                remedy = ('local source supplies them for this build; update registry dependencies before standalone CI'
                          if result['dependencySource'] == 'reactor' else 'advance the registry pin')
                print(f"  REGISTRY package lacks {', '.join('--cedar-' + t for t in result['pinMissingTokens'])}; {remedy}")
            if result.get('pinStaleStyles'):
                remedy = ('local source supplies them for this build; update registry dependencies before standalone CI'
                          if result['dependencySource'] == 'reactor' else 'advance the registry pin')
                print(f"  REGISTRY package predates style changes in {', '.join(result['pinStaleStyles'])}; {remedy}")
            if result['staleAllowances']:
                print(f"  {result['staleAllowances']} baseline allowances are no longer needed; run --prune-baseline")
            for row in rows:
                if args.all or row['status'] == 'new':
                    hint = f"; use {row['replacement']}" if row.get('replacement') else ''
                    print(f"  {row['file']}:{row['line']} [{row['status']}/{row['rule']}] {row['property']}: {row['value']} ({row['id']}){hint}")
        if unused:
            print(f"Unused shared tokens ({len(unused)}): {', '.join(unused)}; adopt or remove them")
        if single:
            print(f"Shared tokens with one reader ({len(single)}): "
                  f"{', '.join(f'{token} ({name})' for token, name in single.items())}; move each value into its reader")
        if dead_recipes:
            print(f"Unused spacing recipes ({len(dead_recipes)}): {', '.join(dead_recipes)}; adopt or remove them")
        if dead_vars:
            print(f"Unused spacing variables ({len(dead_vars)}): {', '.join(dead_vars)}; adopt, privatize or remove them")
        if lone and any(lone.values()):
            print(f"Recipes with one consumer ({sum(map(len, lone.values()))}): "
                  f"{', '.join(f'{len(lone[kind])} {label}' for kind, label in RECIPE_KINDS.items() if lone[kind])}; "
                  'advisory, named under singleConsumerRecipes in --json')
        for error in errors:
            print(error, file=sys.stderr)
    return 2 if errors else int(args.strict and (bool(unused) or bool(single) or bool(dead_recipes) or bool(dead_vars) or any(
        not r['baseline'] or dependency_failed(r) or r['staleAllowances']
        or any(f['status'] == 'new' and f['severity'] == 'gate' for f in r['findings']) for r in reports)))


if __name__ == '__main__':
    sys.exit(main())
