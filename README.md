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
