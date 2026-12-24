# ComfyUI Anim Bridge

Bridge 13 sends Anim the **name and opaque ID** of each open workflow.
Anim sends that identity, a unique request ID, prompt and semantic arguments over
a WebSocket. Bridge delivers frontend commands through ComfyUI's existing socket
and `anim_bridge_command` API event, addressed to one native client, Bridge tab
and connection. Metadata and receipts return through the Bridge socket. No
additional socket is created for this native event. Bridge loads the selected tab, privately maps and validates inputs,
verifies the actual widgets, and calls the tab's native Run action. Only a small
receipt, completion/failure and output file descriptors return to Anim. Anim
never receives the workflow graph or node bindings.

There is no periodic workflow conversion, graph hashing, command polling or task
status polling. Models and generation settings stay in ComfyUI. Keep a ComfyUI
browser or Desktop window open to accept requests. Once queued, completion is
observed on the existing server dispatcher even if that window disconnects.
Update Anim and Bridge together; the socket contract requires Bridge 13.

## Install in ComfyUI-Easy-Install on Windows

1. Close ComfyUI and EZi Desktop.
2. Open the `ComfyUI-Easy-Install\ComfyUI\custom_nodes` folder.
3. Download this repository as a ZIP and extract it there.
4. Rename the extracted folder to `comfyui_anim_bridge`.
5. Confirm the final layout matches the example below.
6. Start `ComfyUI-EZi.bat`, then reload every browser tab where ComfyUI is
   open.

```text
ComfyUI-Easy-Install\ComfyUI\custom_nodes\comfyui_anim_bridge\
  __init__.py
  bridge_protocol.py
  execution_events.py
  web\anim_bridge.js
  web\push_bridge.js
  web\semantic_inputs.js
  web\command_queue.js
  web\input_contract.js
  web\bridge_logging.js
```

If Git is available, you can install it from a Windows terminal instead:

```bat
cd /d "YOUR_COMFYUI_EASY_INSTALL_FOLDER\ComfyUI\custom_nodes"
git clone https://github.com/lazydeveloperkr/ComfyUI-Anim-Bridge.git comfyui_anim_bridge
```

## Install in another ComfyUI distribution

Place this repository at `ComfyUI/custom_nodes/comfyui_anim_bridge`, restart
ComfyUI, and reload every open ComfyUI browser tab.

## Read Bridge diagnostics

Restart ComfyUI after updating Python files, then reload the ComfyUI frontend
to load its JavaScript changes. In the ComfyUI server console or Desktop server
logs, search for `[Anim Bridge]`. Startup prints `server.loaded`; connections
print `socket.connected` and `browser.connected`.

A request prints `command.received`, `command.forward`, then browser stages
`command.received`, `command.started`, `tab.ready`, `inputs.applying`,
`inputs.applied`, `run.started`, `run.received`, followed by `command.receipt`,
`execution.terminal` and `completion.send`. Match entries by `requestId`;
`promptId` links native execution to its receipt. Errors print `command.failed`.
Input-only commands stop after input application and never print `run.started`.
The last printed stage identifies where the request stopped.

For Windows ComfyUI EZ Desktop, use its existing ComfyUI server log view; no
developer-tools shortcut is required. After updating, restart the ComfyUI server
and fully close/reopen its frontend window. `socket.connected` for role browser
should include `frontendBuild: "13-native1"`; `unknown` means the connected frontend
has not loaded the diagnostic build. `browser.socket.ready` confirms that a
server frame reached the frontend and its acknowledgment returned; transport
`comfyui` confirms the native event path.
`command.sent` confirms the server send finished. `browser.message.failed` and
`browser.frontend.error` report decoding/handler errors that previously could
leave the UI silent. These diagnostics locate the failure; they do not certify
that the Windows video-generation problem is fixed.

Native delivery requires a connected ComfyUI execution socket. Missing native
client identity or a disconnected socket fails immediately rather than waiting
30 seconds. Connection IDs reject stale events after Bridge reconnects; a
bounded request-ID set rejects duplicate delivery. A status event updates native
client identity after reconnection; there is no periodic status query.

For an existing server that exposes ComfyUI's internal log endpoint, diagnostics
can be read on demand from `/internal/logs/raw` without copying console text.
This is a ComfyUI internal endpoint and availability depends on its version.
Bridge does not add a remote-control endpoint or automatically poll these logs.

Browser stages are also printed in the frontend developer tools Console, and
forwarded over the existing Bridge socket to the server console. Before that
socket connects, frontend startup/socket errors are visible only in developer
tools (browser: F12 or Command-Option-J on macOS). No periodic logging or extra
connection is added. Logs contain stage/identity/error summaries, never complete
workflows, prompts, media contents or credential payloads.

## Prepare a workflow for Anim

1. Run the workflow successfully in ComfyUI once.
2. Keep the workflow open in a ComfyUI browser tab.
3. Add **Anim Prompt Input** from `Anim / Inputs`. Connect its `prompt`
   output to the positive prompt input used by the workflow. For the built-in
   `CLIP Text Encode` node, convert its `text` widget to an input and connect
   `Anim Prompt Input` there.
4. If the workflow needs the Sequence's clip duration, add **Anim Duration
   Input** from `Anim / Inputs`. Connect its `duration` FLOAT output to the
   workflow component that consumes it, such as a length or frame-count
   calculation.
5. If the Storyboard may send image Assets, add **Anim Image References**.
   Set `max_references` to the maximum number accepted by this workflow. Its
   `images` output is a ComfyUI IMAGE list in the same order as the Asset
   references shown in Anim. Connect it to the workflow component that accepts
   the reference image list.
6. For video or audio Assets, add **Anim Video References** or **Anim Audio
   References**, set each `max_references`, and connect the ordered
   `file_names` output to the matching loader contract in your workflow.
7. Keep a save or output node that produces the file Anim should collect.
8. To name output files after the Storyboard Sequence, add **Anim Sequence
   Output** from `Anim / Inputs`. Convert the save node's `filename_prefix`
   widget to an input, such as on `Save Video` or `Video Combine`, and connect
   the Anim node's `filename_prefix` output to it.
9. Run the workflow once, keep its browser tab open, then refresh and select it
   in Anim.

Model, resolution, aspect ratio, frame count, FPS, sampler, seed, and output
configuration stay in the ComfyUI workflow. Anim changes only the explicit
Anim input node types above or legacy Builder User Inputs.

When a request arrives, Bridge finds the exact name and ID, opens the workflow
through ComfyUI's native graph loader, maps semantic arguments to declared Anim
inputs or Builder inputs, and reads back the widgets before Run. Missing roles,
insufficient capacity and unsupported supplied media fail explicitly; references
are never silently dropped. Input-only requests stop after verified application.
The frontend performs no graph inspection or conversion while idle or listing.

### MiniMax H3 reference-to-video nodes

For a native MiniMax H3 reference-to-video workflow, keep using the shared
**Anim Image References**, **Anim Video References**, and **Anim Audio
References** input nodes. Add one **Anim MiniMax H3 Reference to Video** node
and connect each shared node's `references` output to the matching
`ref_images`, `ref_videos`, or `ref_audios` input.

Reconnect the same stock `CLIP`, video `VAE`, audio `VAE`, prompt, width,
height, and length inputs. Keep the H3 node's `positive` and `LATENT` outputs
connected to the existing guider and sampler. The H3 node loads video frames,
uses each video's embedded soundtrack when present, and loads standalone audio
references. Other loaders, samplers, decoders, and output nodes do not change.

The shared network Reference nodes accept and preserve up to 100 ordered file
paths. The MiniMax H3 adapter enforces the model limits of 9 images, 3 videos,
and 3 standalone audio references and never truncates extras. Bridge validates
those limits privately before Run; the workflow list remains name and ID only.

### MiniMax H3 hi-res reference-to-video workflow

`workflows/minimax_h3_r2v_hires_Anim.json` is the same graph as
`minimax_h3_r2v_Latent Upscaler-fps-up_Anim.json` with a higher output
resolution for 16 GB GPUs such as the RTX 4060 Ti 16GB:

| Setting | Original | Hi-res |
| --- | --- | --- |
| Resolution Selector megapixels (first pass) | 0.2 | 0.3 |
| `MinimaxH3LatentUpscaler3D` megapixels (second pass) | 1.0 | 1.5 |
| Final video decode | `VAEDecode` | `VAEDecodeTiled` (512/64, temporal 64/8) |

At 9:16 the output grows from about 768×1344 to about 928×1664, still
interpolated to 48 fps by RIFE. Generation takes longer. If it runs out of
memory, lower the tiled decode sizes first, then the upscaler target, then the
first-pass megapixels. The in-graph note lists the same order. With 32 GB of
system RAM, start ComfyUI with `--disable-pinned-memory`.

### MiniMax H3 Fused Mystic video workflows and dependencies

Two reference-to-video templates adapt the [source article's attached
Ref2VA workflow](https://note.com/synth_brain/n/naecc37369fde) to Anim inputs:

| Workflow | Sampling | Default output |
| --- | --- | --- |
| [`minimax_h3_fused_mystic_fast4_anim.json`](workflows/minimax_h3_fused_mystic_fast4_anim.json) | 4 steps; upscale branch bypassed | 352×608, 24 FPS |
| [`minimax_h3_fused_mystic_hires4plus4_anim.json`](workflows/minimax_h3_fused_mystic_hires4plus4_anim.json) | 4 steps + learned 2× latent upscale + 4 steps at denoise 0.35 | 704×1216, 24 FPS |

Both use Fused Turbo INT8 with Mystic V2 0.7, 4B ClipProj, Spectrum,
`res_multistep` / `simple`, and sigma shift 12/3. Do not add another Turbo
LoRA: the diffusion model already includes Turbo. Duration defaults to 5
seconds; H3 frame alignment produces 124 frames at that setting. The seed is
fixed, and no RIFE frame interpolation is used.

#### Dependencies

Use ComfyUI v0.37.2 or later with native MiniMax H3 and INT8 ConvRot support,
and Anim Bridge 11. Install these custom nodes, then restart ComfyUI and
reload its frontend:

| Custom nodes | Used by |
| --- | --- |
| [ComfyUI-ClipProj](https://github.com/nicolab28/ComfyUI-ClipProj) | `ClipProjApply` |
| [ComfyUI-Spectrum-MiniMax-H3](https://github.com/xmarre/ComfyUI-Spectrum-MiniMax-H3) | `SpectrumApplyMiniMaxH3` |
| [ComfyUI-KJNodes](https://github.com/kijai/ComfyUI-KJNodes) | resolution, math, FFN chunking and SageAttention patch |
| [ComfyUI-MiniMaxH3_LatentUpscaler](https://github.com/Tr1dae/ComfyUI-MiniMaxH3_LatentUpscaler) | H3 fast VAE decoder, latent upscale and sharpening |
| [ComfyUI-H3-Latent-Upscaler-Mamad8](https://github.com/mamad8c/ComfyUI-H3-Latent-Upscaler-Mamad8) | learned upscaler architecture dependency |

Both JSON files contain the upscale branch, so install its node packs even
when using Fast4. Install a [SageAttention](https://github.com/thu-ml/SageAttention)
build compatible with your PyTorch/CUDA environment for the included `auto`
attention patch; bypass that patch to use ComfyUI's configured attention
backend if SageAttention is unavailable. Compilation is disabled.

Download model weights into the following folders relative to `ComfyUI/`:

| Folder | File | Download source |
| --- | --- | --- |
| `models/diffusion_models/` | `minimax_h3_fused_refdelta_r1024_turbo8_mystic07_int8_convrot.safetensors` | [MATLOWAI Fused Turbo INT8](https://huggingface.co/MATLOWAI/minimax-h3-fused-turbo-int8-convrot) |
| `models/text_encoders/` | `qwen3vl_4b_fp8_scaled.safetensors` | [Comfy-Org Krea-2](https://huggingface.co/Comfy-Org/Krea-2) |
| `models/clip_projections/` | `mmh3-4b-ClipProj-v3.1-mlp.safetensors` | [NicoLab28 ClipProj](https://huggingface.co/NicoLab28/ClipProj-MiniMax-H3) |
| `models/vae/` | `minimax_h3_video_vae_int8_convrot.safetensors` | [Kijai experimental H3](https://huggingface.co/Kijai/MiniMax-H3-experimental) |
| `models/vae/` | `minimax_h3_audio_vae_fp32.safetensors` | [Comfy-Org MiniMax H3](https://huggingface.co/Comfy-Org/MiniMax-H3) |
| `models/h3_latent_upscalers/` | `h3_clean_latent_upscaler_film_epoch200.safetensors` | [Tridae H3LatentUpscaler](https://huggingface.co/Tridae/H3LatentUpscaler) |

The learned upscaler weight is needed when enabling the HiRes branch. Audio
VAE remains required even without audio references because H3 generates
audio/video latents together.

The templates use FFN chunk 4 / threshold 4096, standard CLIP offloading,
and the article's stock H3 VAE decode for the primary output. The HiRes
decoder uses 256-pixel tiles with overlap 64 and CPU image output.
Ensure your ComfyUI core contains [the official H3 tile-composition fix
in PR #16436](https://github.com/Comfy-Org/ComfyUI/pull/16436): older raw-neighbour
blending can produce a grid at tile intersections. Check the implementation
or commit history rather than relying only on the version label.
Spectrum blend is 0.3 with additional offline
replay disabled. Spectrum uses approximate denoising; if motion artifacts
persist, compare the same seed with only Spectrum bypassed.

Open a template manually in ComfyUI and provide images through **Anim Image
References**, a prompt through **Anim Prompt Input**, and optional audio
through **Anim Audio References**. Saved prompt and image paths are blank
so the templates do not depend on another user's local input files. Select
the open video workflow in Anim; the installed image sample API intentionally
does not list video templates. **Anim Duration Input** controls clip length,
and **Anim Sequence Output** supplies the output prefix.

The graphs and dependency selections were checked against a local ComfyUI
v0.37.2 installation. Video generation was not run, so runtime, peak VRAM,
and motion quality are not benchmarked; neither template promises a
particular generation time.

### Prompt node contract

`Anim Prompt Input` is the recommended prompt contract. Anim recognizes it by
its fixed node type, so it does not guess from the workflow's node names. Its
STRING output can feed `CLIP Text Encode.text` or another prompt-processing
node. Do not connect it to the `clip` model socket on `CLIP Text Encode`.

For backward compatibility, a normal text widget exposed as a Builder User
Input is still supported. The exact widget must be the prompt string field,
such as `CLIPTextEncode.text`, not a model, conditioning, or CLIP socket.

### Duration node contract

`Anim Duration Input` receives the Sequence's clip duration, in seconds, as a
FLOAT widget. Anim recognizes it by its fixed node type. Connect its
`duration` output to whichever downstream node in the workflow turns duration
into a model parameter, such as a frame-count or length calculation. The node
does not enforce a duration range beyond the widget's own `min`/`max`; the
workflow decides what values are valid for the selected model.

### Sequence output name contract

`Anim Sequence Output` receives one output file name prefix through its
`filename_prefix` STRING widget and returns the same STRING. Anim builds the
prefix from the Sequence number and name for every run, for example
`S001_Opening` or `S012_거실_공놀이`, and removes characters that are unsafe in
file names or that ComfyUI treats specially, such as `/`, `\`, `:`, and `%`.
The save node then adds its usual counter, so repeated runs of the same
Sequence produce `S012_거실_공놀이_00001.mp4`, `S012_거실_공놀이_00002.mp4`, and
so on.

The node never saves a file itself; the workflow's existing save node still
decides the format and location. Keep the workflow a shared template: do not
type a Sequence name into the save node, because Anim replaces this widget at
execution time. When the node runs without a value from Anim, it returns
`ComfyUI`, the stock save-node default.

### Image reference array contract

`Anim Image References` receives uploaded ComfyUI input file names through its
hidden `image_paths` field, one file per line. Its card UI supports upload,
remove, and drag reorder while preserving the saved order. Anim replaces the
same field at execution time in Asset order. The node validates the paths
against `max_references`, loads every file,
and returns:

- `images`: an IMAGE list preserving Asset reference order
- `masks`: the matching MASK list
- `file_names`: the same STRING list of uploaded file names

The downstream workflow decides how that list is consumed. A downstream node
that uses ComfyUI list processing receives the references in order; a node that
needs the whole list in a single call must implement `INPUT_IS_LIST = True`.
This is different from an IMAGE batch: references can have different sizes and
remain separate list entries.

### Ordered reference image inputs

Use `Anim Image Input` with `image_id` set to `reference_1` through
`reference_8` for image generation. Anim fills them in the order chosen by the
user or agent, regardless of Asset category. Each node receives one uploaded
ComfyUI filename and outputs IMAGE and MASK. Empty inputs output None and are
cleared on every run. Missing files raise an error.

Each image ID must be unique across both required and optional image node
classes. Duplicate IDs block generation. Bridge discovers encoder socket
positions privately and numbers only the filled sockets when composing the
final prompt, matching Qwen's treatment of empty images.

Legacy semantic image IDs remain accepted for compatibility with edit inputs.
`image` is the required source of an image edit; `Anim Optional Image Input`
with `reference_image` remains the optional visual edit reference. These edit
exceptions do not define the reference list used for new image generation.

### Resolution input contract

`Anim Resolution Input` receives the output image size selected in Anim
through its `width` and `height` INT widgets and returns both as INT. Connect
them to the latent size of the workflow, such as `Empty Latent Image`. The
default is 2048×1152 (16:9, 2K). Each side must be between 256 and 4096 and a
multiple of 32, as Qwen-Image-2.1 requires; any other value stops the run
instead of being resized silently.

### Role text input contract

`Anim Text Input` receives one text for a fixed role. Its `text_id` widget is
a dropdown with five values only:

- `scene`: written per Sequence (action, pose, expression, camera, lighting)
- `character_appearance`: stored on the character Asset (face traits, hair,
  makeup) and filled by Anim in every Sequence that uses that character
- `character_appearance_2`, `character_appearance_3`: the same for the second
  and third character; an empty one drops its sentence from the template
- `prompt`: the required image-edit instruction, for example “Make the sky
  warmer but keep every person unchanged.”

Bridge writes the text into the node's `text` STRING widget, and the node
returns it unchanged. Role discovery stays private in Bridge; two text nodes
with the same role block generation. Keep
`Anim Prompt Input` for workflows that take a single prompt.

### Qwen prompt compose contract

`Anim Qwen Prompt Compose` combines the two texts into the one prompt that
`TextEncodeQwenImage21` accepts. Connect `scene` (required) and
`character_appearance` (optional) from the text inputs, and its `prompt`
output to the encoder's `prompt`. The `template` widget defaults to:

```text
{scene}
```

- `{scene}` and `{character_appearance}` become the received texts.
- `{character}`, `{outfit}`, and `{location}` become the `<imageN>` token of
  the matching `Anim Image Input` on the Qwen encoder this node feeds, so the
  appearance sentence always points at the character image even when it is
  not wired to `images.image_1`. A role in the template that is not wired to
  that encoder stops the run.
- An empty `character_appearance` removes the whole sentence that contains it
  instead of leaving `: .` behind. An empty `scene` stops the run.

### Qwen-Image-2.1 generation workflow

`workflows/qwen21_firstframe_anim.json` runs Qwen-Image-2.1 and saves its output
directly. It exposes eight generic optional references, a scene prompt, output
resolution and filename prefix. The compose template is `{scene}`. There is no
Krea2 or H3 face refinement stage.

It requires ComfyUI v0.37.0 or later and the `Comfy-Org/Qwen-Image-2.1`
models `qwen_image_2.1_int8_convrot`, `qwen3vl_8b_int8_convrot`, and
`qwen_image_2.1_vae_bf16`, plus Anim Bridge 10 for ordered reference IDs.

### MiniMax H3 Image generation workflow

`workflows/minimax_h3_image_anim.json` generates a still image with MiniMax H3
Image. Anim sends the prompt and the reference image file names as one ordered
array, plus the output resolution and the filename prefix:

| Anim node | Connected to |
| --- | --- |
| `Anim Prompt Input` | `Anim MiniMax H3 Image Conditioning` `prompt` |
| `Anim Image References` (`max_references` 8) `references` | `Anim MiniMax H3 Image Conditioning` `ref_images` |
| `Anim Resolution Input` | `width`, `height` |
| `Anim Sequence Output` | `Save Image` `filename_prefix` |

**Anim MiniMax H3 Image Conditioning** is the stock `MiniMax H3 Image
Conditioning` node with its per-image sockets replaced by one `ref_images`
input for the `Anim Image References` array. It passes the array, in order, as
`image_1`, `image_2`, …, so the references are `<Picture 1>`, `<Picture 2>`, …
in array order. Without references it runs text-to-image. It is registered only
when ComfyUI includes MiniMax H3 Image. Sampling uses the model's six-step sigma
schedule with `euler` and `BasicGuider` (no CFG). There is no automatic prompt
rewrite, grain cleanup, Edit Lock or upscale stage.

The character's face follows the prompt wording closely. Prompts that keep
the face:

- refer to images as `<Picture N>`, not `<Image N>`;
- name the exact image or sheet panel that is the face reference, and list the
  traits to keep (face shape, eyes, nose, lips, skin tone, hair);
- leave out ages or looks that contradict the reference;
- ask for a gentle expression with the eyes open rather than a wide laugh;
- frame the subject so the face is large, such as a medium close-up.

It requires ComfyUI with MiniMax H3 Image support and the
`Comfy-Org/MiniMax-H3-Image` models `minimax_h3_image_pruned_int8_convrot`,
`qwen3vl_32b_minimax_h3_nvfp4_awq` and `minimax_h3_image_vae_fp16`.

### Krea2 image-edit workflow

`workflows/krea2_image_edit_anim.json` adapts the upstream Krea2 Identity Edit
v1.2 workflow for Anim. It exposes the three content inputs needed by
keyframe editing:

| Anim node | Connected to |
| --- | --- |
| `Anim Image Input` `image` | Required Krea2 source VAE, source patch, and grounded encoder |
| `Anim Optional Image Input` `reference_image` | Optional second VAE, source patch, and grounded-encoder reference |
| `Anim Text Input` `prompt` | `Krea2EditGroundedEncode` `prompt` |
| `Anim Sequence Output` | `Save Image` `filename_prefix` |

The image being edited and the prompt are required. The additional reference
image is optional; its node and optional VAE encoder pass no second reference
into Krea2 when empty. Keyframe editing preselects the current keyframe as the
required source. The workflow
uses Krea2 Turbo plus the Identity Edit v1.2 LoRA and requires the upstream
`lbouaraba/comfyui-krea2edit` custom nodes and their documented model files.
Requires Bridge 9.

### Video and audio reference array contracts

`Anim Video References` and `Anim Audio References` use the same ordered JSON
array and capacity contract. They return a STRING list of ComfyUI input file
names instead of decoding the media, because video and audio node packs use
different runtime datatypes and loader APIs. Connect `file_names` to the loader
or adapter expected by the selected workflow. Normal ComfyUI list processing
handles one file at a time; a custom downstream node that needs the whole array
in one call must implement `INPUT_IS_LIST = True`.

`Anim Audio References` accepts an empty array because many Sequences have
no dialogue or voice timbre. It then returns an empty `file_names` list and an
empty `references` bundle, and **Anim MiniMax H3 Reference to Video** runs
without audio references. A loader connected to `file_names` receives no
files, so that branch must handle "no audio" itself.

`Anim Image References` and `Anim Video References` still reject an empty
array. If one of them is optional for some Sequences, route that branch
through the workflow's own switch/bypass logic, or keep a separate workflow
open and select it in Anim. The Bridge never invents a placeholder image,
video, or audio file because that would silently change the generated result.

## Browser connection cleanup

Reloading a page gives the document a new workflow identity. Its first
metadata message can replace the previous connection in the same session.
Only that connection is retired. Two live tabs can still list the same path
as separate execution targets. A reconnect from the same document keeps its
identity and republishes the current list. Old sockets cannot clear a newer
registration or replay a command.

The server sends a WebSocket ping after 60 seconds of browser inactivity
and allows 30 seconds for the reply, so a brief server stall does not drop a
responsive tab.
A missing pong normally removes a silent connection within about 90 seconds
of its last message. This does not impose a deadline on queued generations.
After reloading a page, refresh the list in Anim and select the new target.

## Running a workflow from its tab

Anim connects to `/anim_bridge/v1/events?role=anim`. The initial and changed
workflow lists contain `{id, name}` only. A command is:

```json
{"event":"command","requestId":"unique","type":"run","id":"opaque","name":"Workflow","parameters":{"prompt":"A scene","durationSeconds":5,"filenamePrefix":"S001_Scene","imageReferences":[],"videoReferences":[],"audioReferences":[]}}
```

Image requests use scene/appearance text, dimensions and semantic image roles.
`type: apply` verifies the widgets without running. Successful application returns
`{event: result, requestId, applied: true}`; a run also returns `promptId`.
Completion is `{event: completed, requestId, promptId, error, files}`. File
entries contain only filename, subfolder, type and optional format. Anim downloads
the indicated files through ComfyUI's normal view route.

`execution_events.py` chains the existing `PromptServer.send_sync` dispatcher,
leaving all original events and return values untouched. Only terminal execution
notifications for active Bridge requests are handed to the server event loop.
Output/status projection uses `get_history(map_function=...)` once on completion,
without deep-copying the prompt graph. There is no extra execution WebSocket,
no browser-side execution JSON parser, and no repeated history/queue request.

Accepted commands have no fixed count limit or automatic timeout. The frontend
applies inputs and submits each command to ComfyUI's native execution queue in
order, without waiting for earlier generations to finish. Completion tracking
does not limit how many new commands can be submitted. Closing the sending Anim
connection does not cancel commands already received by the Bridge. Keep the
ComfyUI server and its selected frontend running until submission is complete;
unsent commands and a server/frontend shutdown are not durable batch storage.
Commands already in ComfyUI's execution queue are not interrupted by a Bridge
disconnection. Explicit cancellation releases command slots; stale
completion cannot complete a newer request. Uncancellable native mutations hold
an editor lease and reject newer mutations promptly until they settle. A socket
reconnection never replays a command; `watch` can recover active or recently
completed prompt IDs (the last 64 terminal results are cached). Unknown IDs
return an explicit tracking error. Browser
pagehide/pageshow handles BFCache restoration with a fresh socket and queue.

The former publish/commands/command_result/apply/queue/load_sample HTTP command
routes are removed. Health and the explicit lightweight sample/list requests
remain available.

## Media input capacity

The `max_references` field on each Anim Image, Video, or Audio References node
is the recommended capacity declaration. Anim reads each capacity separately
and blocks generation when a Sequence contains too many references of that
media type.

Legacy Builder media inputs accept one reference by default. Only a custom
input that truly parses a JSON array should declare a larger `animCapacity`.
Increasing capacity on the built-in `Load Image.image` widget does not make it
an array input. Anim validates image, video, and audio counts before submitting
the workflow and does not silently omit extra references.

## Network and security

The Bridge uses routes on the same ComfyUI server and follows that server's
network and origin policy. It does not add authentication and does not make a
private ComfyUI server safe to expose to the public internet.

Use a trusted LAN or VPN and allow the ComfyUI port only on the intended
private network. Do not forward an unauthenticated ComfyUI port directly to the
public internet.

## Health check

After installation, this ComfyUI route returns the Bridge status:

```text
/anim_bridge/v1/health
```

Expected response:

```json
{"bridgeVersion": 11, "status": "ok"}
```

## Update

For a Git installation, run `git pull` inside the `comfyui_anim_bridge`
folder, then restart ComfyUI and reload its browser tabs.

## License

No open-source license has been granted yet. Copyright (c) LazyDeveloper.

## Ordered Qwen image references (Bridge 10)

`workflows/qwen21_firstframe_anim.json` now generates and saves directly with
Qwen-Image-2.1. It no longer uses Krea2, H3 face tracking, or face stitching.
Use `reference_1` through `reference_8` on Anim Image Input nodes, in the order
chosen in Anim. Empty inputs return no image and are cleared on every run.
The scene prompt may use `{reference_1}`, etc.; Anim resolves those to the
encoder image tokens. Categories such as character, wardrobe or background
are notes for the planner, not runtime slots. Legacy edit nodes remain supported.
Required models: `qwen_image_2.1_int8_convrot.safetensors`,
`qwen3vl_8b_int8_convrot.safetensors`, `qwen_image_2.1_vae_bf16.safetensors`.

### Anim generation modes

Bridge 13 lists installed image templates from an explicit filename allowlist,
without opening or parsing their graphs. This includes the existing
`qwen21_firstframe_anim.json` preset. Keep one ComfyUI frontend with Bridge enabled
open: the selected sample is read on request, imported as a new workflow and run
inside ComfyUI. Its graph never crosses to Anim. Existing tabs and files remain
intact. Open workflows are also selectable; Bridge validates the selected
workflow only when a request arrives.

| Template | Inputs |
| --- | --- |
| `qwen21_text2image_anim.json` | scene text, size, output prefix; no images |
| `qwen21_image_text2image_anim.json` | scene text and up to eight ordered images |
| `krea2_text2image_anim.json` | scene text, size, output prefix; no images |
| `krea2_image_text2image_anim.json` | scene text, required reference_1 and optional reference_2 |

The Krea2 text workflow uses the base Turbo model with eight sampling steps,
without the identity-edit LoRA. The image-guided workflow uses the same
`comfyui-krea2edit` extension and identity-edit LoRA as the existing edit template.
All four expose Anim text, resolution and output inputs. Change the selected
workflow to change generation mode. Remove references explicitly when switching
to a text-only workflow; Anim never discards them automatically.


### Installed sample API (Bridge 13)

- `GET /anim_bridge/v1/samples` returns `{id, name}` entries only and does not
  require a browser session or read graphs.
- A normal socket `run`/`apply` command can select an allowlisted `anim-sample/`
  ID and its exact filename. A live frontend is required to import it.
- The sample is loaded with ComfyUI's normal new-workflow loader; original files
  and existing tabs are preserved. Graphs are private to the server/frontend.

## Verification

`npm test` covers semantic mapping, native tab selection, 1,000-command ordered
batch submission, waiting without expiry, stale work and
BFCache restoration. `python3 -m unittest discover -s test -p 'test*.py'` covers
nodes, sample compatibility, RPC correlation, 1,000-command socket batches,
sender disconnection and the native completion observer. The batch unit tests
use simulated native queue receipts; they do not run GPU models.

For a connection check, start an isolated local ComfyUI instance with this
Bridge and no open workflows. Run the following command using ComfyUI's
Python environment, substituting the test server's port. The check publishes
temporary workflow names, simulates reload and reconnect, and leaves one
socket silent until the server removes it. It submits no generation jobs.

```sh
python test/connection_smoke.py --port 8188
```

For a real no-model Desktop check, opt in to
`test/fixtures/custom_nodes/anim_bridge_smoke` under ComfyUI custom_nodes, open
`test/fixtures/bridge_reference_smoke.json` in Desktop and save it as
`bridge_native_reference_smoke`. Run with ComfyUI's Python environment:

```sh
python test/desktop_smoke.py --count 30 --idle-seconds 1800
```

The probe checks request/prompt/file pairing, actual downloaded image pixels,
duplicate rejection and strict workflow identity. The fixture is never installed
by Bridge itself. It requires no model or paid API. GPU model generation and
Windows memory usage require separate platform/model validation.
