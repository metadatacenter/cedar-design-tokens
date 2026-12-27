import unittest
from pathlib import Path
from style_sources import sources
from check_adoption import findings

class EmbeddedStylesTest(unittest.TestCase):
    def rules(self, path, source):
        return [r for css in sources(Path(path), source) for r in findings(path, css, 2)]

    def test_manual_resize_is_forbidden_in_templates_and_components(self):
        for source in (
            '<textarea style="resize:both"></textarea>',
            '<textarea [style.resize]="mode"></textarea>',
            """<textarea [style.resize]="'vertical'"></textarea>""",
            '<textarea class="resize"></textarea>',
            '<textarea class="md:resize-y"></textarea>',
            '<textarea [class.resize-x]="enabled"></textarea>',
            """<textarea [ngClass]="{'resize-y': enabled}"></textarea>""",
            '<textarea class="[resize:var(--size)]"></textarea>',
        ):
            with self.subTest(source=source):
                self.assertTrue(any(row['rule'] == 'manual-resize' for row in self.rules('x.html', source)))
        self.assertTrue(any(row['rule'] == 'manual-resize' for row in self.rules(
            'x.ts', "@Component({styles: ['textarea { resize: vertical; }']})")))
        self.assertTrue(any(row['rule'] == 'manual-resize' for row in self.rules(
            'x.css', 'textarea { @apply resize-y; }')))
        self.assertEqual(['utility-style', 'utility-style'], [row['rule'] for row in self.rules('x.scss', '.existing { @apply text-sm p-3; }')])
        self.assertEqual([], self.rules('x.html', '<textarea class="resize-none" style="resize:none"></textarea>'))

    def test_component_styles_and_template_preserve_locations(self):
        source = '''// color: red;
@Component({styles: [`a { padding: 7px; }`],
 template: `<div style="color: #fff" [style.font-size.px]="17"></div>`})'''
        rows = self.rules('x.ts', source)
        self.assertEqual(['spacing', 'color', 'typography'], [r['rule'] for r in rows])
        self.assertEqual([2, 3, 3], [r['line'] for r in rows])
        self.assertTrue(all(r['severity'] == 'gate' for r in rows))

    def test_business_strings_are_not_styles(self):
        self.assertEqual([], self.rules('x.ts', "const text = 'color: red'; const payload = {color: 'blue'};"))

    def test_bindings_cannot_hide_dynamic_paint(self):
        for attribute in ['[style.color]="color"', '[ngStyle]="theme"', '[style]="theme"']:
            self.assertEqual('dynamic-style', self.rules('x.html', '<div '+attribute+'></div>')[0]['rule'])
        self.assertEqual([], self.rules('x.html', '<div [style.left.px]="position"></div>'))

    def test_utilities_require_shared_values(self):
        rows = self.rules('x.html', '<div class="flex hover:bg-red-500 p-4 rounded-lg text-[var(--cedar-font-size)]"></div>')
        self.assertEqual(3, len(rows))
        self.assertTrue(all(r['rule'] == 'utility-style' for r in rows))

    def test_geometry_elevation_layers_and_spacing_gate(self):
        rows = self.rules('x.scss', 'a { height: 33px; box-shadow: 0 1px 4px; z-index: 999; gap: 7px; border-radius: 9px; }')
        self.assertEqual(5, len(rows))
        self.assertTrue(all(r['severity'] == 'gate' for r in rows))

    def test_comments_and_semantic_tokens_pass(self):
        self.assertEqual([], self.rules('x.html', '<!-- <div style="color:red"> --> <div style="color:var(--cedar-color-primary)"></div>'))

    def test_bound_utility_classes_and_motion_are_inspected(self):
        for attribute in ['[class.bg-red-500]="active"', "[ngClass]=\"{'p-4': active}\"", "[class]=\"active ? 'shadow-lg' : 'semantic'\""]:
            self.assertEqual('utility-style', self.rules('x.html', '<div '+attribute+'></div>')[0]['rule'])
        self.assertEqual(2, len(self.rules('x.scss', 'a { transition: color 150ms; animation-duration: .2s; }')))
        self.assertEqual([], self.rules('x.scss', 'a { transition: color var(--cedar-motion-duration-fast); }'))

    def test_transition_utilities_are_gated_and_semantic_names_are_not(self):
        def rules(source, path='x.html'):
            return [r['value'] for css in sources(Path(path), source, 4) for r in findings(path, css, 4)]
        for utility in ('transition', 'transition-all', 'transition-colors', 'transition-opacity', 'transition-shadow',
                        'transition-transform', 'transition-[width]', 'hover:transition-colors', '!transition-all'):
            self.assertEqual([utility], rules(f'<div class="{utility}"></div>'), utility)
            self.assertEqual([utility], rules(f'<div [ngClass]="{{\'{utility}\': on}}"></div>'), utility)
        self.assertEqual(['transition-colors'], rules('.a { @apply transition-colors; }', 'x.scss'))
        for name in ('transition-none', 'transition-panel', 'page-transition', 'transition-[var(--cedar-x)]'):
            self.assertEqual([], rules(f'<div class="{name}"></div>'), name)

    def test_imperative_bulk_style_writes_fail_closed(self):
        for source in ("el.setAttribute('style', css)", "Object.assign(el.style, theme)",
                       "el.style[name] = value", "el.style.cssText = css", "@HostBinding('style') theme"):
            self.assertTrue(any(r['rule'] == 'dynamic-style' for r in self.rules('x.ts', source)), source)
        self.assertEqual([], self.rules('x.ts', "el.style.left = x; el.style.setProperty('top', y);"))

    def test_camel_case_bindings_and_axis_gaps_are_checked(self):
        for source in ('<div [style.fontSize]="size"></div>', '<div [style.backgroundColor]="colour"></div>',
                       '<div [style.row-gap]="gap"></div>'):
            self.assertTrue(any(r['rule'] == 'dynamic-style' for r in self.rules('x.html', source)))

    def test_a_page_style_element_and_inline_script_are_inspected(self):
        page = '''<!doctype html>
<html><head>
<style>
  body { margin: 0; padding: 2rem; }
  #status { color: var(--cedar-text-muted); }
</style>
<script src="/bundle.js"></script>
</head><body>
<script>
  status.className = isError ? 'error' : '';
  status.style.color = 'red';
</script>
</body></html>'''
        rows = self.rules('page.html', page)
        self.assertEqual([('dynamic-style', 11), ('spacing', 4)], [(r['rule'], r['line']) for r in rows])
        self.assertEqual([], self.rules('page.html', '<style>a { color: var(--cedar-color-primary); }</style>'))
        unusual_end = "<script>\n  el.style.color = 'red';\n</script\t\n bar>"
        self.assertEqual([('dynamic-style', 2)], [(r['rule'], r['line']) for r in self.rules('page.html', unusual_end)])

    def test_escaped_quotes_in_css_strings_do_not_backtrack(self):
        # Unclosed string with many escaped characters must finish in linear time.
        tricky = 'a { content: "' + ('\\a' * 5000) + '; color: #123456; }'
        rows = findings('x.css', tricky, 2)
        self.assertEqual(['color'], [r['rule'] for r in rows])

    def test_replace_sync_allows_empty_probe_and_inspects_literals(self):
        self.assertEqual([], [r for css in sources(Path('x.ts'), "new CSSStyleSheet().replaceSync('');", 4)
                              for r in findings('x.ts', css, 4)])
        literal_rows = [r for css in sources(Path('x.ts'), "new CSSStyleSheet().replaceSync('a { color: #123456; }');", 4)
                        for r in findings('x.ts', css, 4)]
        self.assertEqual(['color'], [r['rule'] for r in literal_rows])
        interp_rows = [r for css in sources(Path('x.ts'), 'new CSSStyleSheet().replaceSync(`a { color: ${c}; }`);', 4)
                       for r in findings('x.ts', css, 4)]
        self.assertEqual(['dynamic-style'], [r['rule'] for r in interp_rows])
