![Project banner](docs/assets/banner.svg)

# Soul Gen

A Python story/theme pipeline and a React/Remotion video renderer. Story scripts,
visual themes and fixtures are data files; the renderer produces animated scenes.

## Setup

Requirements: Python 3.12+, uv, Node.js 22+ and npm. Video rendering may also need
the browser/runtime downloaded by Remotion and FFmpeg for the optional shell tools.

```sh
git clone https://github.com/pratyushsetu28/soul-gen.git
cd soul-gen
uv sync --frozen
uv run pytest
cd render
npm ci
npm run typecheck
npm run studio
```

Open the local Studio URL printed by Remotion. Start with the `SketchScene`
composition. Story fixtures can reference local voice tracks that are deliberately
not included in this source release; supply your own licensed assets before
rendering those compositions. The Python tests validate story and theme contracts
without a model download or a media render.

The optional voice tools use local Kokoro ONNX assets. Model files and generated
recordings are excluded; see `assets/local/README.md` and `src/soul_gen/tts_kokoro.py`
for the expected paths. Supply the model/voice files yourself and follow their
licenses. No API credentials are required for the basic story/theme test suite.

See `DESIGN.md`, `docs/`, `stories/` and `themes/` for pipeline details. Generated
videos, audio, model weights, local caches and old development history are excluded.
This is a source snapshot; a successful typecheck does not verify every optional
model-dependent rendering path.

## Architecture at a glance

```mermaid
flowchart LR
  Story["Story YAML"] --> Contracts["Pydantic validation"]
  Theme["Visual theme"] --> Contracts
  Contracts --> Fixtures["Structured scene data"]
  Fixtures --> Render["React / Remotion"]
  Assets["Operator-supplied assets"] --> Render
  Render --> Video["Video output"]
```

[Publication verification](VERIFICATION.md) · [GitHub profile](https://github.com/pratyushsetu28)

## Implementation walkthrough
### What is generated, and what is authored

Soul Gen turns structured story and visual-theme data into animated explanations. A scene can use diagrams, labels, icons, maps and drawing effects; the renderer animates those primitives frame by frame. Narration timing connects spoken lines with scene duration. The checked-in project is an authoring/rendering pipeline, not a trained text-to-video model or a complete autonomous script-writing agent.

Two related contracts are present: a diagram-oriented `Storyboard` for `SketchScene`, and story-oriented fixtures for `StoryVideo`. `render/src/Root.tsx` registers the Remotion compositions **`SketchScene`** and **`Story`** and computes their duration from scene timings or audio duration.

| Path | Responsibility |
| --- | --- |
| `src/soul_gen/schemas.py` | Pydantic scene, element, camera, timing and storyboard contracts |
| `src/soul_gen/story.py` | Strict story YAML schema, source metadata, script lines and layer expansion |
| `src/soul_gen/theme.py`, `themes/` | Theme loading and visual/voice configuration |
| `src/soul_gen/icons.py`, `maps.py` | Reusable icon and map material |
| `src/soul_gen/optimize/` | Structural optimization and validity gates |
| `src/soul_gen/tts_kokoro.py` | Optional local Kokoro narration and timing |
| `stories/` | Authored story YAML examples |
| `scripts/make_fixture.py` | Builds a storyboard fixture through the real Python schemas |
| `scripts/build_story.py` | Story/theme loading, source/review gate, narration and timed scene generation |
| `render/src/SketchScene.tsx`, `render/src/story/` | React/Remotion scene rendering |
| `tests/` | Story, structure and theme contract checks |

### Work through the pipeline

After the basic installation above, first run `uv run pytest` and `npm run typecheck` in `render/`. These paths do not need an API key, external model download or finished audio/video assets. In Studio, inspect the visual fixtures and check whether any referenced local photos or audio are missing before rendering.

To validate an authored story without generating audio, run from the repository root:

```sh
uv run python -c 'from src.soul_gen.story import load_story; s = load_story("little-cloud"); print(s.id, len(s.script))'
```

Read `stories/little-cloud.yaml` alongside `src/soul_gen/story.py` before editing its fields. The story builder checks factual source metadata and review fields before building. Its `--draft` option is for drafting and is not equivalent to an approved final rendering path. Check each source yourself; schema validation only establishes structure, not factual truth.

A narrated build uses `uv run python scripts/build_story.py <story-id>` after supplying the local Kokoro model/voice files documented in `assets/local/README.md`, as well as authorized assets. It creates timed scene/voice outputs for the renderer. This optional command was **not** executed in the publication checks. Generated recordings, music, models and videos are not distributed in this repository.

### Design decisions and limits

- **Validated data between stages:** Python schemas make scene structure explicit before React consumes it. The renderer also has TypeScript types; changes to either side need contract checks.
- **Theme-driven reuse:** visual identity and voice settings are data, so multiple stories can share rendering machinery.
- **Deterministic frame rendering:** Remotion maps scene state to video frames; a successful typecheck alone does not establish visual quality or audio synchronization.
- **Human review metadata:** story sources and approval fields record an editorial step. They are not a substitute for source verification.

The tested evidence is **36 passing Python tests** plus renderer dependency installation and typecheck. No model-dependent narration, full video render, music generation or factual validation of every sample script was performed.

### References

- [Remotion documentation](https://www.remotion.dev/docs/) — frame-based React video rendering.
- [Pydantic models](https://docs.pydantic.dev/latest/concepts/models/) — typed validation at the Python data boundary.
- [Kokoro ONNX](https://github.com/thewh1teagle/kokoro-onnx) — optional local speech runtime; model/voice assets have their own setup and licenses.
- [DESIGN.md](DESIGN.md) and the repository's [docs](docs/) — project-specific pipeline and design reasoning.

These are implementation references. The repository does not claim to reproduce a neural video-generation research paper. [CI setup](.github/CI-SETUP.md) is an example configuration, not an active Actions workflow.
