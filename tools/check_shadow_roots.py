"""Every shadow root a CEDAR component renders into carries the shared root contracts.

A stylesheet reaches only the shadow tree that loads it, so a component that renders into its own
shadow root includes, at the top level of its own stylesheets, the icon foreground contract, the
reduced-motion rule and the ban on manual text-area resizing, as an application includes them in its
global stylesheet. A root whose templates hold a native checkbox or radio button also themes every
one of them there: a rule scoped to one row leaves the next checkbox in the browser's own blue.

A component's lengths are in px, because `rem` resolves against the root element of the embedding
page, which a component neither sets nor can see. The shared spacing recipes keep the one length
that is still in `rem`, so a consumer that applies the recipe states none of its own.

The roots, and the stylesheets that count as each one's own, are the ones the focus-ring check finds.
"""
import hashlib
import json
import posixpath
import re
from pathlib import Path

from check_focus_states import COMMENT, CONSUMERS, LOADS, PACKAGE, SHADOW, includes, resolve, roots, top_level
from style_sources import masked, sources

# Each contract: what it is called, the module and mixins that carry it, and the compiled stylesheet.
CONTRACTS = (
    ('shared icon colours', 'icon-contract', ('styles',), 'icon-contract.css',
     'icon-contract.styles or import icon-contract.css'),
    ('reduced motion', 'motion', ('reduced-motion',), 'motion.css', 'motion.reduced-motion or import motion.css'),
    ('text-area resizing', 'base', ('document', 'no-textarea-resize'), 'base.css',
     'base.no-textarea-resize or base.document, or import base.css'),
)
CHOICE = re.compile(r'<input\b[^>]*?\btype\s*=\s*["\'](checkbox|radio)["\']', re.S)
CHOICE_SELECTOR = re.compile(r'input\[type=["\']?(checkbox|radio)["\']?\]')
RELATIVE_IMPORT = re.compile(r'(?:\bfrom|\bimport\s*\(?)\s*[\'"](\.[^\'"]+)[\'"]')
TEMPLATE_URL = re.compile(r'templateUrl\s*:\s*[\'"]([^\'"]+)[\'"]')
REM = re.compile(r'(?<![\w.-])-?(?:\d*\.)?\d+rem\b')
# A Sass comment may also follow a declaration; the slashes of a URL do not start one.
STYLE_COMMENT = re.compile(r'/\*.*?\*/|(?<!:)//[^\n]*', re.S)
SCRIPT_COMMENT = re.compile(r'/\*.*?\*/|<!--.*?-->|(?m:^[ \t]*//[^\n]*)', re.S)


def choices(component, read, names):
    """The native choices in a component's template and in those of every component it reaches."""
    found, seen, pending = set(), set(), [component]
    while pending:
        path = pending.pop()
        if path in seen or path not in names:
            continue
        seen.add(path)
        source = SCRIPT_COMMENT.sub('', read(path))
        directory = posixpath.dirname(path)
        # A template sits between backticks in the component's file or in a file of its own; a
        # selector string that names a checkbox is neither an element nor matched here.
        found.update(CHOICE.findall(source))
        for url in TEMPLATE_URL.findall(source):
            template = posixpath.normpath(posixpath.join(directory, url))
            if template in names:
                found.update(CHOICE.findall(SCRIPT_COMMENT.sub('', read(template))))
        for target in RELATIVE_IMPORT.findall(source):
            stem = posixpath.normpath(posixpath.join(directory, target))
            pending += [name for name in (stem + '.ts', posixpath.join(stem, 'index.ts')) if name in names]
    return found


def themed_choices(path, read, names, base, seen=frozenset()):
    """The choice types a stylesheet themes in an unscoped rule, directly or through a local module."""
    if path in seen or path not in names:
        return set()
    source = COMMENT.sub('', read(path))
    found, controls = set(), set()
    for match in LOADS.finditer(source):
        if not top_level(source, match.start()):
            continue
        kind, target, alias = match.groups()
        if kind == 'use' and target == f'{PACKAGE}/controls':
            controls.add(alias or 'controls')
        elif not target.startswith(('@', 'sass:', '~', 'http')):
            local = resolve(target, posixpath.dirname(path), names, base)
            if local:
                found |= themed_choices(local, read, names, base, seen | {path})
    for match in re.finditer(r'(?:^|[;{}])([^;{}]*)\{([^{}]*)', source):
        if top_level(source, match.start(1)) and any(
                alias in controls for alias in re.findall(r'@include\s+([\w-]+)\.native-choice\b', match[2])):
            for selector in match[1].split(','):
                choice = CHOICE_SELECTOR.fullmatch(selector.strip())
                if choice:
                    found.add(choice[1])
    return found


def rem_lengths(read, names, base):
    """Each `rem` length in a stylesheet or an authored style of a component's own sources."""
    for name in sorted(names):
        path = Path(name)
        if (not name.startswith(posixpath.join(base, 'src/')) or path.suffix not in ('.scss', '.css', '.html', '.ts')
                or '.spec.' in name or {'assets', 'fixtures', '__tests__'}.intersection(path.parts)):
            continue
        reported = set()
        for snippet in sources(path, read(name), 4):
            clean = STYLE_COMMENT.sub(lambda match: masked(match[0]), snippet)
            for match in REM.finditer(clean):
                line = clean.count('\n', 0, match.start()) + 1
                if (line, match[0]) not in reported:
                    reported.add((line, match[0]))
                    yield name, line, match[0]


def findings(read, names):
    names = set(names)
    manifest = next((name for name in sorted(names) if name == 'package.json' or re.fullmatch(r'[^/]+-src/package\.json', name)), None)
    if not manifest or json.loads(read(manifest)).get('name') not in CONSUMERS:
        return
    base = posixpath.dirname(manifest)
    shadowed = [(path, sheets) for path, sheets, _ in roots(read, names, base)
                if path.endswith('.ts') and SHADOW.search(read(path))]
    if not shadowed:
        return
    rows = []
    for path, sheets in shadowed:
        for contract, module, mixins, stylesheet, remedy in CONTRACTS:
            if not any(includes(sheet, read, names, base, module=module, mixins=mixins, stylesheet=stylesheet) for sheet in sheets):
                rows.append((path, 1, 'shadow-root-coverage', contract,
                             f'This component renders into its own shadow root, so one of its stylesheets must include {remedy} at its top level.'))
        missing = choices(path, read, names) - set().union(*(themed_choices(sheet, read, names, base) for sheet in sheets), set())
        for kind in sorted(missing):
            rows.append((path, 1, 'shadow-root-coverage', 'native choices',
                         f"This shadow root holds a native {kind}, so one of its stylesheets must include controls.native-choice in an unscoped input[type='{kind}'] rule."))
    rows += [(name, line, 'rem-length', 'length', value) for name, line, value in rem_lengths(read, names, base)]
    for path, line, rule, prop, value in rows:
        yield {'id': hashlib.sha256(f'{path}|{rule}|{prop}|{value}'.encode()).hexdigest()[:20],
               'file': path, 'line': line, 'rule': rule, 'property': prop, 'value': value, 'severity': 'gate'}
