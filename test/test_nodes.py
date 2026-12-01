import asyncio
import importlib.util
import json
import pathlib
import sys
import types
import unittest


class _Routes:
    def get(self, _path):
        return lambda function: function

    def post(self, _path):
        return lambda function: function


class _LoadImage:
    @classmethod
    def IS_CHANGED(cls, file_name):
        return f'changed:{file_name}'

    def load_image(self, file_name):
        return (f'image:{file_name}', f'mask:{file_name}')


class _VAEEncode:
    def encode(self, vae, pixels):
        return (f'latent:{vae}:{pixels}',)


class _ComfyNode:
    pass


class _CustomType:
    def __init__(self, type_name):
        self.type_name = type_name

    def Input(self, input_id, **kwargs):
        return types.SimpleNamespace(
            id=input_id,
            type_name=self.type_name,
            **kwargs,
        )


class _StockMiniMaxH3ReferenceToVideo:
    RETURN_TYPES = ('CONDITIONING', 'LATENT')
    RETURN_NAMES = ('positive', 'LATENT')
    CATEGORY = 'model/conditioning/minimax'
    last_execute = None

    @classmethod
    def INPUT_TYPES(cls):
        return {
            'required': {
                'clip': ('CLIP',),
                'vae': ('VAE',),
                'audio_vae': ('VAE',),
                'prompt': ('STRING',),
                'width': ('INT',),
                'height': ('INT',),
                'length': ('INT',),
                'ref_image_size': (['match', 'max'],),
            },
            'optional': {
                'ref_images': ('AUTOGROW',),
                'ref_videos': ('AUTOGROW',),
                'ref_video_audios': ('AUTOGROW',),
                'ref_audios': ('AUTOGROW',),
            },
        }

    @classmethod
    def define_schema(cls):
        return types.SimpleNamespace(
            node_id='MiniMaxH3ReferenceToVideo',
            display_name='MiniMax H3 Reference to Video',
            description='',
            inputs=[
                types.SimpleNamespace(id=input_id)
                for input_id in (
                    'clip',
                    'vae',
                    'audio_vae',
                    'prompt',
                    'width',
                    'height',
                    'length',
                    'ref_image_size',
                    'ref_images',
                    'ref_videos',
                    'ref_video_audios',
                    'ref_audios',
                )
            ],
        )

    @classmethod
    def execute(cls, **kwargs):
        cls.last_execute = kwargs
        return ('positive', 'latent')


class _StockMiniMaxH3ImageConditioning:
    last_execute = None

    @classmethod
    def define_schema(cls):
        return types.SimpleNamespace(
            node_id='MiniMaxH3ImageConditioning',
            display_name='MiniMax H3 Image Conditioning',
            description='',
            inputs=[
                types.SimpleNamespace(id=input_id)
                for input_id in ('clip', 'vae', 'prompt', 'width', 'height', 'images')
            ],
        )

    @classmethod
    def execute(cls, **kwargs):
        cls.last_execute = kwargs
        return ('positive', 'latent')


class _ImageTensor:
    def __init__(self, name):
        self.name = name
        self.shape = (1, 64, 96, 3)


class _Frames:
    def __init__(self, values):
        self.values = list(values)

    def __len__(self):
        return len(self.values)

    def __getitem__(self, index):
        if isinstance(index, list):
            return _Frames(self.values[item] for item in index)
        return self.values[index]


class _VideoFile:
    def __init__(self, path):
        self.path = path

    def get_components(self):
        frame_rate = 30 if 'first' in self.path else 24
        return types.SimpleNamespace(
            images=_Frames(range(frame_rate)),
            audio=f'video-audio:{self.path}',
            frame_rate=frame_rate,
        )


class _Waveform:
    def __init__(self, value):
        self.value = value

    def unsqueeze(self, axis):
        return ('batched-waveform', axis, self.value)


def _load_bridge():
    aiohttp_module = types.ModuleType('aiohttp')
    aiohttp_module.web = types.SimpleNamespace(
        json_response=lambda payload, status=200: (payload, status),
    )
    aiohttp_module.WSMsgType = types.SimpleNamespace(TEXT=1)
    nodes_module = types.ModuleType('nodes')
    nodes_module.LoadImage = _LoadImage
    nodes_module.VAEEncode = _VAEEncode
    comfy_api_module = types.ModuleType('comfy_api')
    comfy_api_latest_module = types.ModuleType('comfy_api.latest')
    comfy_api_latest_module.io = types.SimpleNamespace(
        ComfyNode=_ComfyNode,
        Custom=_CustomType,
    )
    comfy_api_latest_module.InputImpl = types.SimpleNamespace(
        VideoFromFile=_VideoFile,
    )
    comfy_extras_module = types.ModuleType('comfy_extras')
    audio_module = types.ModuleType('comfy_extras.nodes_audio')
    audio_module.load = lambda path: (_Waveform(path), 48000)
    minimax_module = types.ModuleType('comfy_extras.nodes_minimax_h3')
    minimax_module.MiniMaxH3ReferenceToVideo = (
        _StockMiniMaxH3ReferenceToVideo
    )
    minimax_module.MiniMaxH3ImageConditioning = (
        _StockMiniMaxH3ImageConditioning
    )
    server_module = types.ModuleType('server')
    server_module.PromptServer = type(
        'PromptServer',
        (),
        {'instance': types.SimpleNamespace(routes=_Routes(), send_sync=lambda *args: None)},
    )
    folder_paths_module = types.ModuleType('folder_paths')
    folder_paths_module.get_annotated_filepath = (
        lambda file_name: f'/input/{file_name}'
    )
    folder_paths_module.exists_annotated_filepath = (
        lambda file_name: not file_name.startswith('missing')
    )
    sys.modules['aiohttp'] = aiohttp_module
    sys.modules['nodes'] = nodes_module
    sys.modules['server'] = server_module
    sys.modules['comfy_api'] = comfy_api_module
    sys.modules['comfy_api.latest'] = comfy_api_latest_module
    sys.modules['comfy_extras'] = comfy_extras_module
    sys.modules['comfy_extras.nodes_audio'] = audio_module
    sys.modules['comfy_extras.nodes_minimax_h3'] = minimax_module
    sys.modules['folder_paths'] = folder_paths_module
    path = pathlib.Path(__file__).parents[1] / '__init__.py'
    spec = importlib.util.spec_from_file_location('anim_bridge_test_module', path, submodule_search_locations=[str(path.parent)])
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


bridge = _load_bridge()


class _JsonRequest:
    def __init__(self, body):
        self.body = body

    async def json(self):
        return self.body


class AnimBridgeNodeTest(unittest.TestCase):
    def test_prompt_input_returns_the_string(self):
        self.assertEqual(bridge.AnimPromptInput().emit('prompt'), ('prompt',))

    def test_duration_input_returns_a_float(self):
        self.assertEqual(bridge.AnimDurationInput().emit(5.0), (5.0,))
        self.assertEqual(bridge.AnimDurationInput().emit('5.5'), (5.5,))

    def test_duration_input_declares_a_float_widget(self):
        inputs = bridge.AnimDurationInput.INPUT_TYPES()['required']

        self.assertEqual(inputs['duration'][0], 'FLOAT')
        self.assertEqual(inputs['duration'][1]['default'], 5.0)
        self.assertEqual(inputs['duration'][1]['step'], 1.0)

    def test_sequence_output_returns_the_filename_prefix(self):
        self.assertEqual(
            bridge.AnimSequenceOutput().emit('S003_거실_공놀이'),
            ('S003_거실_공놀이',),
        )

    def test_sequence_output_falls_back_to_the_stock_prefix(self):
        self.assertEqual(bridge.AnimSequenceOutput().emit('  '), ('ComfyUI',))

    def test_sequence_output_declares_a_string_widget(self):
        inputs = bridge.AnimSequenceOutput.INPUT_TYPES()['required']

        self.assertEqual(list(inputs), ['filename_prefix'])
        self.assertEqual(inputs['filename_prefix'][0], 'STRING')
        self.assertEqual(bridge.AnimSequenceOutput.RETURN_TYPES, ('STRING',))

    def test_image_references_preserve_array_order(self):
        result = bridge.AnimImageReferences().load(
            'one.png\ntwo.png',
            2,
        )
        self.assertEqual(result[0], ['image:one.png', 'image:two.png'])
        self.assertEqual(result[1], ['mask:one.png', 'mask:two.png'])
        self.assertEqual(result[2], ['one.png', 'two.png'])
        self.assertEqual(result[3], ('image:one.png', 'image:two.png'))
        self.assertEqual(
            bridge.AnimImageReferences.RETURN_TYPES[-1],
            'ANIM_IMAGE_REFERENCES',
        )

    def test_image_reference_node_declares_hidden_paths_and_configurable_capacity(self):
        inputs = bridge.AnimImageReferences.INPUT_TYPES()['required']

        self.assertTrue(inputs['image_paths'][1]['hidden'])
        self.assertEqual(inputs['max_references'][1]['default'], 100)
        self.assertEqual(inputs['max_references'][1]['max'], 100)

        with self.assertRaisesRegex(ValueError, 'allows 1'):
            bridge.AnimImageReferences().load('one.png\ntwo.png', 1)

    def test_minimax_h3_wrapper_preserves_stock_connections_and_image_order(self):
        first = _ImageTensor('first')
        second = _ImageTensor('second')
        ref_videos = ('first.mp4', 'second.mp4')
        ref_audios = ('voice.wav', 'music.wav')

        result = bridge.AnimMiniMaxH3ReferenceToVideo.execute(
            clip='clip',
            vae='video-vae',
            audio_vae='audio-vae',
            prompt='prompt',
            width=1344,
            height=768,
            length=124,
            ref_image_size='max',
            ref_images=(first, second),
            ref_videos=ref_videos,
            ref_audios=ref_audios,
        )

        self.assertEqual(result, ('positive', 'latent'))
        forwarded = _StockMiniMaxH3ReferenceToVideo.last_execute
        self.assertEqual(
            list(forwarded['ref_images']),
            ['ref_image_0', 'ref_image_1'],
        )
        self.assertIs(forwarded['ref_images']['ref_image_0'], first)
        self.assertIs(forwarded['ref_images']['ref_image_1'], second)
        self.assertEqual(
            list(forwarded['ref_videos']),
            ['ref_video_0', 'ref_video_1'],
        )
        self.assertEqual(len(forwarded['ref_videos']['ref_video_0']), 24)
        self.assertEqual(len(forwarded['ref_videos']['ref_video_1']), 24)
        self.assertEqual(
            list(forwarded['ref_video_audios']),
            ['ref_video_audio_0', 'ref_video_audio_1'],
        )
        self.assertEqual(
            list(forwarded['ref_audios']),
            ['ref_audio_0', 'ref_audio_1'],
        )
        self.assertEqual(
            forwarded['ref_audios']['ref_audio_0']['sample_rate'],
            48000,
        )
        self.assertEqual(forwarded['prompt'], 'prompt')
        self.assertEqual(forwarded['width'], 1344)
        self.assertEqual(forwarded['height'], 768)
        self.assertEqual(forwarded['length'], 124)
        self.assertEqual(forwarded['ref_image_size'], 'max')

    def test_minimax_h3_wrapper_enforces_the_model_limit_of_9(self):
        images = tuple(_ImageTensor(str(index)) for index in range(10))

        with self.assertRaisesRegex(ValueError, 'at most 9'):
            bridge.AnimMiniMaxH3ReferenceToVideo.execute(
                clip='clip',
                vae='video-vae',
                audio_vae='audio-vae',
                prompt='prompt',
                width=1344,
                height=768,
                length=124,
                ref_images=images,
            )

    def test_minimax_h3_wrapper_enforces_video_and_audio_limits(self):
        with self.assertRaisesRegex(ValueError, 'at most 3 video references'):
            bridge.AnimMiniMaxH3ReferenceToVideo.execute(
                clip='clip',
                vae='video-vae',
                audio_vae='audio-vae',
                prompt='prompt',
                width=1344,
                height=768,
                length=124,
                ref_videos=tuple(f'video-{index}.mp4' for index in range(4)),
            )

        with self.assertRaisesRegex(ValueError, 'at most 3 audio references'):
            bridge.AnimMiniMaxH3ReferenceToVideo.execute(
                clip='clip',
                vae='video-vae',
                audio_vae='audio-vae',
                prompt='prompt',
                width=1344,
                height=768,
                length=124,
                ref_audios=tuple(f'audio-{index}.wav' for index in range(4)),
            )

    def test_audio_references_accept_an_empty_array(self):
        self.assertEqual(
            bridge.AnimAudioReferences().emit('[]', 3),
            ([], ()),
        )

    def test_video_references_accept_an_empty_array(self):
        self.assertEqual(
            bridge.AnimVideoReferences().emit('[]', 3),
            ([], ()),
        )

    def test_minimax_h3_wrapper_runs_without_video_references(self):
        _, empty_videos = bridge.AnimVideoReferences().emit('[]', 3)

        result = bridge.AnimMiniMaxH3ReferenceToVideo.execute(
            clip='clip',
            vae='video-vae',
            audio_vae='audio-vae',
            prompt='prompt',
            width=1344,
            height=768,
            length=124,
            ref_images=(_ImageTensor('first'),),
            ref_videos=empty_videos,
        )

        self.assertEqual(result, ('positive', 'latent'))
        forwarded = _StockMiniMaxH3ReferenceToVideo.last_execute
        self.assertIsNone(forwarded['ref_videos'])

    def test_minimax_h3_wrapper_runs_without_audio_references(self):
        _, empty_audio = bridge.AnimAudioReferences().emit('[]', 3)

        result = bridge.AnimMiniMaxH3ReferenceToVideo.execute(
            clip='clip',
            vae='video-vae',
            audio_vae='audio-vae',
            prompt='prompt',
            width=1344,
            height=768,
            length=124,
            ref_images=(_ImageTensor('first'),),
            ref_audios=empty_audio,
        )

        self.assertEqual(result, ('positive', 'latent'))
        forwarded = _StockMiniMaxH3ReferenceToVideo.last_execute
        self.assertIsNone(forwarded['ref_audios'])

    def test_minimax_h3_wrapper_replaces_only_the_stock_image_input(self):
        schema = bridge.AnimMiniMaxH3ReferenceToVideo.define_schema()
        inputs = {input_spec.id: input_spec for input_spec in schema.inputs}

        self.assertEqual(schema.node_id, 'AnimMiniMaxH3ReferenceToVideo')
        self.assertEqual(inputs['ref_images'].type_name, 'ANIM_IMAGE_REFERENCES')
        self.assertEqual(inputs['ref_videos'].type_name, 'ANIM_VIDEO_REFERENCES')
        self.assertEqual(inputs['ref_audios'].type_name, 'ANIM_AUDIO_REFERENCES')
        self.assertIn('ref_video_audios', inputs)

    def test_minimax_h3_image_passes_the_reference_array_in_order(self):
        first = _ImageTensor('first')
        second = _ImageTensor('second')
        result = bridge.AnimMiniMaxH3ImageConditioning.execute(
            clip='clip',
            prompt='<Picture 1> on <Picture 2>',
            width=1664,
            height=2496,
            vae='vae',
            ref_images=(first, second),
        )
        self.assertEqual(result, ('positive', 'latent'))
        forwarded = _StockMiniMaxH3ImageConditioning.last_execute
        self.assertEqual(list(forwarded['images']), ['image_1', 'image_2'])
        self.assertIs(forwarded['images']['image_1'], first)
        self.assertIs(forwarded['images']['image_2'], second)
        self.assertEqual(forwarded['prompt'], '<Picture 1> on <Picture 2>')
        self.assertEqual((forwarded['width'], forwarded['height']), (1664, 2496))
        self.assertEqual(forwarded['vae'], 'vae')

    def test_minimax_h3_image_runs_text_to_image_without_references(self):
        bridge.AnimMiniMaxH3ImageConditioning.execute(
            clip='clip', prompt='prompt', width=0, height=0,
        )
        self.assertIsNone(_StockMiniMaxH3ImageConditioning.last_execute['images'])

    def test_minimax_h3_image_rejects_a_non_reference_input(self):
        with self.assertRaisesRegex(TypeError, 'Anim Image References'):
            bridge.AnimMiniMaxH3ImageConditioning.execute(
                clip='clip', prompt='p', width=0, height=0, ref_images='a.png',
            )

    def test_minimax_h3_image_replaces_only_the_stock_images_input(self):
        schema = bridge.AnimMiniMaxH3ImageConditioning.define_schema()
        ids = [input_spec.id for input_spec in schema.inputs]
        self.assertEqual(schema.node_id, 'AnimMiniMaxH3ImageConditioning')
        self.assertEqual(ids, ['clip', 'vae', 'prompt', 'width', 'height', 'ref_images'])
        self.assertEqual(schema.inputs[-1].type_name, 'ANIM_IMAGE_REFERENCES')
        self.assertIs(
            bridge.NODE_CLASS_MAPPINGS['AnimMiniMaxH3ImageConditioning'],
            bridge.AnimMiniMaxH3ImageConditioning,
        )

    def test_video_and_audio_references_preserve_array_order(self):
        payload = json.dumps(['first.mp4', 'second.mp4'])
        self.assertEqual(
            bridge.AnimVideoReferences().emit(payload, 2),
            (
                ['first.mp4', 'second.mp4'],
                ('first.mp4', 'second.mp4'),
            ),
        )
        audio_payload = json.dumps(['music.wav', 'voice.wav'])
        self.assertEqual(
            bridge.AnimAudioReferences().emit(audio_payload, 2),
            (
                ['music.wav', 'voice.wav'],
                ('music.wav', 'voice.wav'),
            ),
        )
        self.assertEqual(
            bridge.AnimVideoReferences.RETURN_TYPES[-1],
            'ANIM_VIDEO_REFERENCES',
        )
        self.assertEqual(
            bridge.AnimAudioReferences.RETURN_TYPES[-1],
            'ANIM_AUDIO_REFERENCES',
        )

    def test_minimax_h3_adds_no_model_specific_reference_loader(self):
        self.assertNotIn(
            'AnimMiniMaxH3ReferenceImageLoader',
            bridge.NODE_CLASS_MAPPINGS,
        )
        self.assertIn(
            'AnimMiniMaxH3ReferenceToVideo',
            bridge.NODE_CLASS_MAPPINGS,
        )

    def test_duration_input_is_registered(self):
        self.assertIs(
            bridge.NODE_CLASS_MAPPINGS['AnimDurationInput'],
            bridge.AnimDurationInput,
        )
        self.assertEqual(
            bridge.NODE_DISPLAY_NAME_MAPPINGS['AnimDurationInput'],
            'Anim Duration Input',
        )

    def test_sequence_output_is_registered(self):
        self.assertIs(
            bridge.NODE_CLASS_MAPPINGS['AnimSequenceOutput'],
            bridge.AnimSequenceOutput,
        )
        self.assertEqual(
            bridge.NODE_DISPLAY_NAME_MAPPINGS['AnimSequenceOutput'],
            'Anim Sequence Output',
        )

    def test_reference_capacity_is_enforced(self):
        with self.assertRaisesRegex(ValueError, 'allows 1'):
            bridge.AnimVideoReferences().emit(
                json.dumps(['first.mp4', 'second.mp4']),
                1,
            )

    def test_image_input_loads_the_file_for_its_role(self):
        self.assertEqual(
            bridge.AnimImageInput().load('outfit', ' outfit.webp '),
            ('image:outfit.webp', 'mask:outfit.webp'),
        )

    def test_image_input_offers_ordered_references_and_legacy_roles(self):
        image_id = bridge.AnimImageInput.INPUT_TYPES()['required']['image_id']
        self.assertEqual(
            image_id[0],
            [
                'character',
                'character_2',
                'character_3',
                'outfit',
                'location',
                'keyframe_reference',
                'image',
                *('reference_' + str(index) for index in range(1, 9)),
            ],
        )
        self.assertEqual(image_id[1]['default'], 'reference_1')

    def test_image_input_loads_a_keyframe_reference(self):
        self.assertEqual(
            bridge.AnimImageInput().load('keyframe_reference', 'kf.png'),
            ('image:kf.png', 'mask:kf.png'),
        )

    def test_optional_reference_image_input_can_be_empty(self):
        image_id = bridge.AnimOptionalImageInput.INPUT_TYPES()['required'][
            'image_id'
        ]
        self.assertEqual(image_id[0], ['reference_image'])
        self.assertEqual(
            bridge.AnimOptionalImageInput().load('reference_image', ''),
            (None, None),
        )
        self.assertEqual(
            bridge.AnimOptionalVAEEncode().encode('vae', None),
            (None,),
        )
        self.assertEqual(
            bridge.AnimOptionalVAEEncode().encode('vae', 'pixels'),
            ('latent:vae:pixels',),
        )

    def test_image_input_rejects_an_unknown_role(self):
        with self.assertRaisesRegex(ValueError, 'unknown image_id "face"'):
            bridge.AnimImageInput().load('face', 'face.png')

    def test_image_input_outputs_no_image_when_empty(self):
        self.assertEqual(
            bridge.AnimImageInput().load('keyframe_reference', '  '),
            (None, None),
        )

    def test_image_input_rejects_a_missing_file(self):
        with self.assertRaisesRegex(ValueError, 'not in the ComfyUI input'):
            bridge.AnimImageInput().load('character', 'missing.png')

    def test_image_input_reruns_when_the_file_changes(self):
        self.assertEqual(
            bridge.AnimImageInput.IS_CHANGED('character', 'char.png'),
            'changed:char.png',
        )
        self.assertEqual(bridge.AnimImageInput.IS_CHANGED('character', ''), '')

    def test_resolution_input_returns_width_and_height(self):
        self.assertEqual(
            bridge.AnimResolutionInput().emit(1152, 2048),
            (1152, 2048),
        )

    def test_resolution_input_declares_32_pixel_steps_and_2k_default(self):
        required = bridge.AnimResolutionInput.INPUT_TYPES()['required']
        self.assertEqual(required['width'][1]['default'], 2048)
        self.assertEqual(required['height'][1]['default'], 1152)
        self.assertEqual(required['width'][1]['step'], 32)
        self.assertEqual(required['height'][1]['step'], 32)

    def test_resolution_input_rejects_sizes_off_the_32_pixel_grid(self):
        with self.assertRaisesRegex(ValueError, 'height 1080 is not a multiple'):
            bridge.AnimResolutionInput().emit(1920, 1080)

    def test_resolution_input_rejects_sizes_out_of_range(self):
        with self.assertRaisesRegex(ValueError, 'width 8192 is outside'):
            bridge.AnimResolutionInput().emit(8192, 1152)

    def test_image_and_resolution_inputs_are_registered(self):
        self.assertIs(
            bridge.NODE_CLASS_MAPPINGS['AnimImageInput'],
            bridge.AnimImageInput,
        )
        self.assertIs(
            bridge.NODE_CLASS_MAPPINGS['AnimResolutionInput'],
            bridge.AnimResolutionInput,
        )
        self.assertEqual(
            bridge.NODE_DISPLAY_NAME_MAPPINGS['AnimImageInput'],
            'Anim Image Input',
        )
        self.assertEqual(
            bridge.NODE_DISPLAY_NAME_MAPPINGS['AnimResolutionInput'],
            'Anim Resolution Input',
        )

    def test_installed_samples_are_listed_without_browser(self):
        payload, status = asyncio.run(bridge.anim_bridge_samples(None))
        self.assertEqual(status, 200)
        ids = {item['id'] for item in payload['workflows']}
        self.assertIn('anim-sample/qwen21_text2image_anim.json', ids)
        self.assertIn('anim-sample/qwen21_firstframe_anim.json', ids)
        self.assertTrue(all(set(item) == {'id', 'name'} for item in payload['workflows']))
        self.assertIn('anim-sample/krea2_image_text2image_anim.json', ids)
        self.assertNotIn('anim-sample/qwen21_firstframe_3ref.json', ids)
        self.assertNotIn('anim-sample/krea2_image_edit_anim.json', ids)

    def test_selected_sample_reads_are_allowlisted(self):
        self.assertIsNone(bridge._load_image_sample('anim-sample/../../__init__.py'))
        self.assertTrue(bridge._load_image_sample('anim-sample/krea2_text2image_anim.json')['nodes'])

    def test_health_reports_reference_only_socket_protocol(self):
        payload, _ = asyncio.run(bridge.anim_bridge_health(None))
        self.assertEqual(payload['bridgeVersion'], 13)
        self.assertEqual(payload['transport'], 'websocket')

    def _qwen_graph(self, character_slot='images.image_1'):
        return {
            '1': {'class_type': 'AnimImageInput', 'inputs': {'image_id': 'character', 'image': 'c.png'}},
            '2': {'class_type': 'AnimImageInput', 'inputs': {'image_id': 'outfit', 'image': 'o.png'}},
            '25': {'class_type': 'AnimQwenPromptCompose', 'inputs': {}},
            '14': {
                'class_type': 'TextEncodeQwenImage21',
                'inputs': {
                    'prompt': ['25', 0],
                    character_slot: ['1', 0],
                    'images.image_3': ['2', 0],
                },
            },
        }

    def test_text_input_returns_the_text_for_its_role(self):
        self.assertEqual(
            bridge.AnimTextInput().emit('scene', 'She laughs.'),
            ('She laughs.',),
        )
        text_id = bridge.AnimTextInput.INPUT_TYPES()['required']['text_id']
        self.assertEqual(
            text_id[0],
            [
                'scene',
                'character_appearance',
                'character_appearance_2',
                'character_appearance_3',
                'prompt',
            ],
        )

    def test_image_edit_roles_are_available(self):
        image_id = bridge.AnimImageInput.INPUT_TYPES()['required']['image_id']
        optional_image_id = bridge.AnimOptionalImageInput.INPUT_TYPES()[
            'required'
        ]['image_id']
        text_id = bridge.AnimTextInput.INPUT_TYPES()['required']['text_id']
        self.assertIn('image', image_id[0])
        self.assertIn('reference_image', optional_image_id[0])
        self.assertIn('prompt', text_id[0])

    def test_text_input_rejects_an_unknown_role(self):
        with self.assertRaisesRegex(ValueError, 'unknown text_id "style"'):
            bridge.AnimTextInput().emit('style', 'noir')

    def test_prompt_compose_uses_the_character_token_from_the_graph(self):
        (prompt,) = bridge.AnimQwenPromptCompose().compose(
            'She sits at the bar.',
            'The character from {character}: {character_appearance}. {scene}',
            'freckles, red braid',
            prompt=self._qwen_graph('images.image_2'),
            unique_id='25',
        )
        self.assertEqual(
            prompt,
            'The character from <image2>: freckles, red braid. '
            'She sits at the bar.',
        )

    def test_prompt_compose_resolves_every_role_in_the_template(self):
        (prompt,) = bridge.AnimQwenPromptCompose().compose(
            'Walks in.',
            '{character} wears {outfit}. {scene}',
            prompt=self._qwen_graph(),
            unique_id='25',
        )
        self.assertEqual(prompt, '<image1> wears <image3>. Walks in.')

    def test_prompt_compose_resolves_the_keyframe_reference(self):
        graph = self._qwen_graph()
        graph['4'] = {
            'class_type': 'AnimImageInput',
            'inputs': {'image_id': 'keyframe_reference', 'image': 'k.png'},
        }
        graph['14']['inputs']['images.image_4'] = ['4', 0]
        (prompt,) = bridge.AnimQwenPromptCompose().compose(
            'She opens the door.',
            'Continue {keyframe_reference}. {scene}',
            prompt=graph,
            unique_id='25',
        )
        self.assertEqual(prompt, 'Continue <image4>. She opens the door.')

    def test_prompt_compose_drops_the_sentence_of_an_empty_image(self):
        graph = self._qwen_graph()
        graph['4'] = {
            'class_type': 'AnimImageInput',
            'inputs': {'image_id': 'keyframe_reference', 'image': ''},
        }
        graph['14']['inputs']['images.image_4'] = ['4', 0]
        template = (
            'The character from {character}: {character_appearance}. '
            'Keep the place of the earlier keyframe {keyframe_reference}. '
            '{scene}'
        )
        (prompt,) = bridge.AnimQwenPromptCompose().compose(
            'She opens the door.',
            template,
            'freckles',
            prompt=graph,
            unique_id='25',
        )
        self.assertEqual(
            prompt,
            'The character from <image1>: freckles. She opens the door.',
        )

        graph['4']['inputs']['image'] = 'kf.png'
        (prompt,) = bridge.AnimQwenPromptCompose().compose(
            'She opens the door.',
            template,
            'freckles',
            prompt=graph,
            unique_id='25',
        )
        self.assertEqual(
            prompt,
            'The character from <image1>: freckles. Keep the place of the '
            'earlier keyframe <image4>. She opens the door.',
        )

    def test_prompt_compose_names_up_to_three_characters(self):
        graph = self._qwen_graph()
        graph['5'] = {
            'class_type': 'AnimImageInput',
            'inputs': {'image_id': 'character_2', 'image': 'mina.png'},
        }
        graph['6'] = {
            'class_type': 'AnimImageInput',
            'inputs': {'image_id': 'character_3', 'image': ''},
        }
        graph['14']['inputs']['images.image_5'] = ['5', 0]
        graph['14']['inputs']['images.image_6'] = ['6', 0]
        template = (
            'The character from {character}: {character_appearance}. '
            'The second character from {character_2}: '
            '{character_appearance_2}. '
            'The third character from {character_3}: '
            '{character_appearance_3}. {scene}'
        )
        (prompt,) = bridge.AnimQwenPromptCompose().compose(
            'They hug at the door.',
            template,
            'pink hair',
            'short black hair',
            'ignored without an image',
            prompt=graph,
            unique_id='25',
        )
        self.assertEqual(
            prompt,
            'The character from <image1>: pink hair. The second character '
            'from <image5>: short black hair. They hug at the door.',
        )

    def test_prompt_compose_drops_an_unwired_optional_character(self):
        (prompt,) = bridge.AnimQwenPromptCompose().compose(
            'She waves.',
            'The character from {character}: {character_appearance}. '
            'The second character from {character_2}: '
            '{character_appearance_2}. {scene}',
            'pink hair',
            'black hair',
            prompt=self._qwen_graph(),
            unique_id='25',
        )
        self.assertEqual(
            prompt,
            'The character from <image1>: pink hair. She waves.',
        )

    def test_prompt_compose_drops_the_empty_appearance_sentence(self):
        (prompt,) = bridge.AnimQwenPromptCompose().compose(
            'She sits at the bar.',
            'The character from {character}: {character_appearance}. {scene}',
            '  ',
            prompt=self._qwen_graph(),
            unique_id='25',
        )
        self.assertEqual(prompt, 'She sits at the bar.')

    def test_prompt_compose_requires_a_scene(self):
        with self.assertRaisesRegex(ValueError, 'no scene text'):
            bridge.AnimQwenPromptCompose().compose(
                ' ',
                'The character from {character}: {character_appearance}. {scene}',
                'freckles',
            )

    def test_prompt_compose_rejects_a_role_not_wired_to_the_encoder(self):
        graph = self._qwen_graph()
        del graph['14']['inputs']['images.image_1']
        with self.assertRaisesRegex(ValueError, 'no character Anim Image Input'):
            bridge.AnimQwenPromptCompose().compose(
                'Walks in.',
                'The character from {character}: {character_appearance}. {scene}',
                'freckles',
                prompt=graph,
                unique_id='25',
            )

    def test_text_input_and_prompt_compose_are_registered(self):
        self.assertEqual(
            bridge.NODE_DISPLAY_NAME_MAPPINGS['AnimTextInput'],
            'Anim Text Input',
        )
        self.assertEqual(
            bridge.NODE_DISPLAY_NAME_MAPPINGS['AnimQwenPromptCompose'],
            'Anim Qwen Prompt Compose',
        )


    def test_generic_tokens_compact_empty_encoder_inputs(self):
        graph = {
            '1': {'class_type': 'AnimImageInput', 'inputs': {'image_id': 'reference_1', 'image': 'first.png'}},
            '2': {'class_type': 'AnimImageInput', 'inputs': {'image_id': 'reference_2', 'image': ''}},
            '3': {'class_type': 'AnimImageInput', 'inputs': {'image_id': 'reference_3', 'image': 'third.png'}},
            '14': {'class_type': 'TextEncodeQwenImage21', 'inputs': {
                'prompt': ['25', 0], 'images.image_1': ['2', 0],
                'images.image_2': ['3', 0], 'images.image_3': ['1', 0]}},
        }
        result = bridge.AnimQwenPromptCompose().compose(
            'Use {reference_1} and {reference_3}.', '{scene}',
            prompt=graph, unique_id='25')
        self.assertEqual(result, ('Use <image2> and <image1>.',))
        self.assertEqual(bridge.AnimImageInput().load('reference_8', ''), (None, None))

    def test_qwen_generation_workflow_has_no_face_refinement_and_valid_links(self):
        workflow = json.loads((pathlib.Path(__file__).parent.parent / 'workflows' / 'qwen21_firstframe_anim.json').read_text())
        nodes = {node['id']: node for node in workflow['nodes']}
        refs = [node['widgets_values'][0] for node in nodes.values() if node['type'] == 'AnimImageInput']
        self.assertEqual(set(refs), {f'reference_{i}' for i in range(1, 9)})
        self.assertFalse(any('Krea' in node['type'] or 'H3Face' in node['type'] for node in nodes.values()))
        self.assertEqual(nodes[25]['widgets_values'], ['{scene}'])
        self.assertEqual(bridge.ANIM_QWEN_PROMPT_TEMPLATE, '{scene}')
        for link_id, source, source_slot, target, target_slot, _ in workflow['links']:
            self.assertIn(link_id, nodes[source]['outputs'][source_slot]['links'])
            self.assertEqual(nodes[target]['inputs'][target_slot]['link'], link_id)
        self.assertTrue(any(link[1] == 17 and link[3] == 18 and link[4] == 0 for link in workflow['links']))


if __name__ == '__main__':
    unittest.main()
