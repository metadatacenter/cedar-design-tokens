import json
import unittest
from check_shadow_roots import findings

TOKENS = '@org.metadatacenter/cedar-design-tokens'
ELEMENT = """import { Row } from './row';
@Component({
  selector: 'cedar-x',
  template: `<x-row />`,
  styleUrls: ['../styles.scss', './x.scss'],
  encapsulation: ViewEncapsulation.ShadowDom,
})"""
STYLES = f"""@use '{TOKENS}/base';
@use '{TOKENS}/controls';
@use '{TOKENS}/icon-contract' as icons;
@use '{TOKENS}/motion';
@include base.document;
@include icons.styles;
@include motion.reduced-motion;
input[type='checkbox'],
input[type='radio'] {{
  @include controls.native-choice;
}}
"""


class ShadowRootsTest(unittest.TestCase):
    def setUp(self):
        self.files = {
            'package.json': '{"name":"cedar-embeddable-designer"}',
            'src/app/x.ts': ELEMENT,
            'src/app/row.ts': "@Component({ templateUrl: './row.html' })\nexport class Row {}",
            'src/app/row.html': '<input name="on" type="checkbox" />',
            'src/app/x.scss': ':host { display: block; }',
            'src/styles.scss': STYLES,
        }

    def check(self):
        return [(row['file'], row['property']) for row in findings(self.files.__getitem__, self.files)]

    def missing(self, source):
        self.files['src/styles.scss'] = source
        return [prop for _, prop in self.check()]

    def test_a_root_that_carries_every_contract_passes(self):
        self.assertEqual([], self.check())

    def test_each_contract_is_required(self):
        for include, name in [('@include base.document;', 'text-area resizing'), ('@include icons.styles;', 'shared icon colours'),
                              ('@include motion.reduced-motion;', 'reduced motion'), ('@include controls.native-choice;', 'native choices')]:
            for replacement in ['', f'/* {include} */', f'.scoped {{ {include} }}' if name != 'native choices' else '']:
                self.assertEqual([name], self.missing(STYLES.replace(include, replacement)), (name, replacement))

    def test_the_narrower_resize_recipe_and_compiled_stylesheets_count(self):
        self.assertEqual([], self.missing(STYLES.replace('base.document', 'base.no-textarea-resize')))
        self.assertEqual(['text-area resizing'], self.missing(STYLES.replace('base.document', 'base.no-monospace')))
        choice = STYLES[STYLES.index("input[type='checkbox']"):]
        imports = ''.join(f"@import '{TOKENS}/{name}.css';\n" for name in ('base', 'icon-contract', 'motion'))
        self.assertEqual([], self.missing(f"@use '{TOKENS}/controls';\n{imports}{choice}"))

    def test_a_contract_may_come_through_a_local_module(self):
        self.files['src/_roots.scss'] = STYLES
        self.assertEqual([], self.missing("@use './roots';"))

    def test_native_choices_need_an_unscoped_rule_for_each_type_in_reach(self):
        unscoped = "input[type='checkbox'],\ninput[type='radio'] {"
        self.assertEqual(['native choices'], self.missing(STYLES.replace(unscoped, ".row input[type='checkbox'] {")))
        self.assertEqual([], self.missing(STYLES.replace(unscoped, "input[type='checkbox'] {")))
        self.files['src/app/row.html'] += '<input type="radio" />'
        self.assertEqual(['native choices'], self.missing(STYLES.replace(unscoped, "input[type='checkbox'] {")))
        # A root that reaches no native choice needs no rule for one.
        self.files['src/app/x.ts'] = ELEMENT.replace("import { Row } from './row';", '')
        self.assertEqual([], self.missing(STYLES.replace('@include controls.native-choice;', '')))

    def test_rem_is_refused_in_every_authored_style_of_a_component(self):
        self.files['src/app/x.scss'] = '.a { max-width: min(60rem, 100%); }\n.b { top: 0.35rem; } // 2rem'
        self.files['src/app/row.html'] += '<p style="width: 4rem">3rem of text</p>'
        self.files['src/app/row.ts'] += '\nconst o = { styles: [`.c { width: 5rem; }`] };'
        self.assertEqual([('src/app/row.html', 'length'), ('src/app/row.ts', 'length'), ('src/app/x.scss', 'length'),
                          ('src/app/x.scss', 'length')], self.check())
        rows = [row for row in findings(self.files.__getitem__, self.files) if row['file'].endswith('x.scss')]
        self.assertEqual([(1, '60rem'), (2, '0.35rem')], [(row['line'], row['value']) for row in rows])

    def test_the_shared_tree_inset_and_test_files_are_not_a_consumers_rem(self):
        self.files['src/app/x.scss'] = f"@use '{TOKENS}/spacing';\n.node {{ @include spacing.apply(padding-left, term-picker-tree-inset); }}"
        self.files['src/app/x.spec.ts'] = 'const o = { styles: [`.c { width: 5rem; }`] };'
        self.assertEqual([], self.check())

    def test_applications_that_own_their_document_are_outside_the_contract(self):
        self.files = {
            'package.json': '{"name":"cedar-workspace"}',
            'angular.json': json.dumps({'projects': {'w': {'architect': {'build': {'options': {'styles': ['src/styles.scss']}}}}}}),
            'src/styles.scss': '.a { max-width: 90rem; }',
        }
        self.assertEqual([], self.check())
        for files in [{'package.json': '{"name":"cedar-template-editor"}'}, {'pom.xml': ''}]:
            self.files = files
            self.assertEqual([], self.check())


if __name__ == '__main__':
    unittest.main()
