import json
import pathlib
import unittest


class Krea2ImageEditWorkflowTest(unittest.TestCase):
    def setUp(self):
        path = (
            pathlib.Path(__file__).parents[1]
            / 'workflows'
            / 'krea2_image_edit_anim.json'
        )
        self.workflow = json.loads(path.read_text(encoding='utf-8'))
        self.nodes = {node['id']: node for node in self.workflow['nodes']}

    def test_exposes_required_source_optional_reference_and_prompt(self):
        source = self.nodes[72]
        reference = self.nodes[90]
        prompt = self.nodes[111]
        self.assertEqual(source['type'], 'AnimImageInput')
        self.assertEqual(source['widgets_values'][0], 'image')
        self.assertEqual(reference['type'], 'AnimOptionalImageInput')
        self.assertEqual(reference['widgets_values'][0], 'reference_image')
        self.assertEqual(reference['mode'], 0)
        self.assertEqual(prompt['type'], 'AnimTextInput')
        self.assertEqual(prompt['widgets_values'][0], 'prompt')
        self.assertNotEqual(prompt['widgets_values'][1].strip(), '')

        roles = [
            node['widgets_values'][0]
            for node in self.nodes.values()
            if node['type'] in {
                'AnimImageInput',
                'AnimOptionalImageInput',
                'AnimTextInput',
            }
        ]
        self.assertEqual(roles, ['image', 'reference_image', 'prompt'])

    def test_wires_the_source_and_prompt_to_krea2_edit(self):
        links = {link[0]: link for link in self.workflow['links']}
        self.assertEqual(links[28][1:5], [111, 0, 84, 1])
        self.assertEqual(links[12][1:5], [72, 0, 84, 2])
        self.assertEqual(links[18][1:5], [90, 0, 84, 3])
        self.assertEqual(self.nodes[84]['type'], 'Krea2EditGroundedEncode')
        self.assertEqual(self.nodes[79]['type'], 'Krea2EditModelPatch')
        self.assertEqual(self.nodes[73]['type'], 'VAEEncode')
        self.assertEqual(self.nodes[92]['type'], 'AnimOptionalVAEEncode')
        self.assertEqual(links[29][1:5], [112, 0, 29, 1])


class Krea2GroundedEncodeValuesTest(unittest.TestCase):
    """Krea2 Edit Grounded Encode keeps three widget values, prompt first,
    even when its prompt is linked. A missing prompt value shifts
    grounding_px to '' and ComfyUI fails to read it as an INT."""

    def test_every_grounded_encode_has_an_int_grounding_px(self):
        folder = pathlib.Path(__file__).parents[1] / 'workflows'
        checked = 0
        for path in sorted(folder.glob('*.json')):
            workflow = json.loads(path.read_text(encoding='utf-8'))
            for node in workflow.get('nodes', []):
                if node.get('type') != 'Krea2EditGroundedEncode':
                    continue
                values = node['widgets_values']
                with self.subTest(workflow=path.name, node=node['id']):
                    self.assertEqual(len(values), 3)
                    self.assertIsInstance(values[1], int)
                checked += 1
        self.assertGreater(checked, 0)


if __name__ == '__main__':
    unittest.main()

class GenericGenerationWorkflowsTest(unittest.TestCase):
    def test_four_templates_have_valid_links_and_anim_inputs(self):
        folder = pathlib.Path(__file__).parents[1] / 'workflows'
        for model, mode, count in [('qwen21','text2image',0), ('qwen21','image_text2image',8), ('krea2','text2image',0), ('krea2','image_text2image',2)]:
            with self.subTest(model=model, mode=mode):
                workflow = json.loads((folder / f'{model}_{mode}_anim.json').read_text())
                nodes = {n['id']: n for n in workflow['nodes']}
                images = [n for n in nodes.values() if n['type'] in ['AnimImageInput', 'AnimOptionalImageInput']]
                self.assertEqual([n['widgets_values'][0] for n in images], [f'reference_{i+1}' for i in range(count)])
                self.assertTrue(any(n['type']=='AnimTextInput' and n['widgets_values'][0]=='scene' for n in nodes.values()))
                self.assertTrue(any(n['type']=='AnimResolutionInput' for n in nodes.values()))
                self.assertTrue(any(n['type']=='AnimSequenceOutput' for n in nodes.values()))
                for link in workflow['links']:
                    self.assertIn(link[0], nodes[link[1]]['outputs'][link[2]]['links'])
                    self.assertEqual(nodes[link[3]]['inputs'][link[4]]['link'], link[0])
                if mode=='text2image':
                    self.assertFalse(any(n['type']=='Krea2EditModelPatch' for n in nodes.values()))


class MiniMaxH3ImageWorkflowTest(unittest.TestCase):
    def setUp(self):
        path = (
            pathlib.Path(__file__).parents[1]
            / 'workflows'
            / 'minimax_h3_image_anim.json'
        )
        self.workflow = json.loads(path.read_text(encoding='utf-8'))
        self.nodes = {node['id']: node for node in self.workflow['nodes']}
        self.links = {link[0]: link for link in self.workflow['links']}

    def of_type(self, node_type):
        return [n for n in self.nodes.values() if n['type'] == node_type]

    def source(self, node, input_name):
        entry = next(i for i in node['inputs'] if i['name'] == input_name)
        link = self.links[entry['link']]
        return self.nodes[link[1]], link[2]

    def test_links_are_consistent(self):
        for link in self.workflow['links']:
            self.assertIn(link[0], self.nodes[link[1]]['outputs'][link[2]]['links'])
            self.assertEqual(self.nodes[link[3]]['inputs'][link[4]]['link'], link[0])

    def test_ordered_references_feed_matching_picture_slots(self):
        # Anim fills reference_N in order; the stock node skips empty slots,
        # so the filled references become <Picture 1..N> in the same order.
        images = self.of_type('AnimImageInput')
        self.assertEqual(
            [n['widgets_values'][0] for n in images],
            [f'reference_{i}' for i in range(1, 9)],
        )
        self.assertFalse(self.of_type('AnimOptionalImageInput'))
        self.assertFalse(self.of_type('VAEEncode'))
        [conditioning] = self.of_type('MiniMaxH3ImageConditioning')
        for index in range(1, 9):
            node, slot = self.source(conditioning, f'images.image_{index}')
            self.assertEqual(node['widgets_values'][0], f'reference_{index}')
            self.assertEqual(slot, 0)

    def test_scene_resolution_and_output_are_anim_inputs(self):
        [conditioning] = self.of_type('MiniMaxH3ImageConditioning')
        prompt, _ = self.source(conditioning, 'prompt')
        self.assertEqual(prompt['type'], 'AnimTextInput')
        self.assertEqual(prompt['widgets_values'][0], 'scene')
        width, width_slot = self.source(conditioning, 'width')
        height, height_slot = self.source(conditioning, 'height')
        self.assertEqual(width['type'], 'AnimResolutionInput')
        self.assertEqual((width['id'], width_slot), (height['id'], height_slot - 1))
        [save] = self.of_type('SaveImage')
        prefix, _ = self.source(save, 'filename_prefix')
        self.assertEqual(prefix['type'], 'AnimSequenceOutput')

    def test_samples_without_cfg_on_the_conditioning_latent(self):
        [conditioning] = self.of_type('MiniMaxH3ImageConditioning')
        [sampler] = self.of_type('SamplerCustomAdvanced')
        latent, slot = self.source(sampler, 'latent_image')
        self.assertEqual((latent['id'], slot), (conditioning['id'], 1))
        guider, _ = self.source(sampler, 'guider')
        self.assertEqual(guider['type'], 'BasicGuider')
        sigmas, _ = self.source(sampler, 'sigmas')
        self.assertEqual(len(sigmas['widgets_values'][0].split(',')), 7)
