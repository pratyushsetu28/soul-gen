# soul-gen — Design Document

**Status:** Milestone 3, implemented and running end-to-end.
**Date:** 2026-07-12
**Author:** Pratyush Kumar (with Claude)
**Scope:** The complete, as-built design of soul-gen — a fully-local, evidence-grounded pipeline
that turns sourced research into narrated, hand-drawn explainer videos. Layer 1 (the generation
pipeline) is described as *shipped*; Layer 2 (the self-improvement loop) is described at design
level with the parts that exist today (the `optimize` inner loop) called out as built.

> New here? Read the **[README](README.md)** first for how to install and run. This document is
> the *why and how* behind the machine.

---

## 0. Change log

Design evolved through research, user decisions, and implementation. Each entry states what
changed and why, so the reasoning isn't lost.

| Date | Change | Why / evidence |
|------|--------|----------------|
| 2026-07-11 | **Initial design committed** | Two-layer architecture (deterministic pipeline + autoresearch-style feedback loop). |
| 2026-07-11 | **Render engine: Manim → Remotion** | Hand-sketch aesthetic lives in JS/SVG (rough.js, `evolvePath()` stroke drawing). Manim is math-precise, wrong for a loose sketch look. |
| 2026-07-11 | **TTS default: Kokoro → Chatterbox** (design-time intent) | User priority was the most natural voice + cloning. *(See the 2026-07-12 correction: the shipped M3 build runs **Kokoro**, not Chatterbox.)* |
| 2026-07-11 | **Grounding is structural, not hoped-for** | A `claim_id` threads research → story → visuals → screen; the pipeline refuses to render if it's broken. This is the differentiator. |
| 2026-07-11 | **Feedback loop optimizes instructions, not code** | Honest reading of Karpathy `autoresearch`: optimize the verifiable, keep/discard on an objective metric, human-anchored. |
| 2026-07-11 | **Added per-stage multi-model strategies + `budget`/`cost` config** | One dial (`budget`) scales the model roster; a separate `cost` block is a runtime spend guard. |
| **2026-07-12** | **DESIGN.md rewritten to match the shipped M3 build** | The original doc described a 9-stage design (`ingest→research→script→storyboard→tts→align→render→mux→eval`). The shipped build differed materially; the current 15-stage reconciliation is in §0.1 and §5.1. |
| **2026-07-12** | **Human-gated YouTube private-draft delivery** | Added `publish_metadata` (now stage 16) plus a separate dry-run-by-default `publish` command. The uploader re-checks real quality artifacts, requires `--confirm`, and never uploads directly as public. Full diagrams and threat model: `docs/youtube-publish-design.md`. |
| **2026-07-12** | **Research moat above generation** | Added a replaceable producer → versioned `research_brief.json` boundary and a fail-closed stage 1 policy gate. Top-level `topic`, `sources`, and `research` form the simple request contract; channel identity/publishing stay under `channel`. Full design: `docs/channel-research-design.md`. |

### 0.1 What actually shipped vs. the original design (honest reconciliation)

The original design was a pre-build plan. The implemented system diverged in ways worth stating
plainly rather than papering over:

| Original design said | The shipped M3 build does | Why |
|---|---|---|
| 9 stages, ending in `eval` | **16 stages**, beginning with channel research validation and ending in reviewable `publish_metadata`; media assembly still ends at `mux`. Quality is enforced by `grounding` (hard) + `story_quality` (soft), not a monolithic `eval`. | Grounding-as-you-go is cheaper and fails earlier than a post-hoc eval; publishing stays a separate human-gated command. |
| A `script` stage (flat narration beats) | A **`story`** stage: a fixed **7-beat** storytelling spine (hook → … → close), layperson-first. | A flat script reads like a slideshow; the 7-beat arc is watchable. See `docs/story-design.md`. |
| No impact stage | An **`impact`** stage mints `k*` claims from *external* sources (adoption, cost, capability) and merges them into the factsheet. | The paper explains the mechanism; impact explains *why you should care* — the story ends on it. |
| TTS default = Chatterbox | TTS = **Kokoro** (ONNX, local, near-real-time on Apple Silicon). | Chatterbox's Apple-Silicon support was undocumented (a flagged risk); Kokoro is the proven local path. |
| `eval` + LLM-judge panel | A per-run **`optimize`** loop (structural + vision critique → improve → keep best) runs *inside* Layer 1, before render. | Fixing the video before shipping it beats scoring it after. |
| Artifacts named `01_sources.json` … | Flat names: `sources.json`, `factsheet.json`, `story.json`, … | Simpler; resume keys on file existence. |

The design *rationale* (D1–D9 in §3), the two-layer framing, and the grounding invariant carried
through unchanged. The rest of this document describes the system **as built**.

---

## 1. One-paragraph summary

`soul-gen` takes a **brief** ("explain Attention Is All You Need") plus **evidence** (an exhaustive
operator-supplied PDF set or, when absent, a sourced hash-bound research brief, plus optional impact
URLs) and produces a narrated,
hand-drawn-feel **`final.mp4`** in which
every on-screen or spoken *fact* traces back to a cited source claim. It is a **deterministic,
resumable pipeline** of 16 stages: the *creative* stages (research, impact, story, story-heal,
visual direction, self-optimization) are Claude calls behind one `LLMProvider` seam; the
*mechanical* stages (research validation, ingest, tts, align, storyboard, render, mux, publish metadata) are plain local tools. A structural
**grounding gate** makes "backed by evidence" a checkable invariant rather than a prompt
aspiration, and a warn-first **story-quality gate** measures whether the narration actually works
for a non-technical viewer.

```mermaid
flowchart LR
    WEB["🔗 explicit web sources"] --> RB["research_brief.json<br/>sourced + hash-bound"]
    PDF["📄 operator PDF set"] --> CHOICE{"operator sources<br/>present?"}
    RB --> CHOICE
    CHOICE -->|yes: PDFs only| ENGINE["⚙️ soul-gen<br/>(16-stage pipeline)"]
    CHOICE -->|no: research brief| ENGINE
    ENGINE --> MP4["🎬 final.mp4<br/>narrated · drawn · grounded"]
    style PDF fill:#1f3a4d,stroke:#5b9bd5,color:#fff
    style WEB fill:#1f3a4d,stroke:#5b9bd5,color:#fff
    style RB fill:#3d3d1f,stroke:#d5c95b,color:#fff
    style ENGINE fill:#3d2d5e,stroke:#a678de,color:#fff
    style MP4 fill:#1f4d2d,stroke:#5bd57f,color:#fff
```

---

## 2. Goals and non-goals

### Goals
1. **Brief + evidence → watchable MP4**, fully local, no paid *hosted* APIs required beyond the LLM.
2. **Hand-sketch aesthetic**: diagrams appear to be *drawn* as the narrator speaks.
3. **Evidence-grounded**: every on-screen/spoken fact carries a `claim_id` resolving to a source; ungrounded facts are a hard failure.
4. **Story, not slideshow**: a coherent 7-beat spoken narrative aimed at a layperson.
5. **Deterministic, resumable**: same stages, same order; a crash at `render` resumes from `storyboard`.
6. **Swappable seams** for the three volatile things: the LLM transport, the TTS engine, the render backend.
7. **Improvability**: a per-run self-optimization loop now; an offline instruction-tuning loop later.

### Non-goals
- The literal "hand holding a marker" — deferred; v1 ships the being-drawn stroke effect without a tracking hand (§8).
- Text-to-video generative models, avatars/talking heads, a hosted multi-tenant web UI, fine-tuning any model.

---

## 3. Key decisions (and why)

| # | Decision | Rationale |
|---|---|---|
| D1 | **Claude Agent SDK as the inner engine** | Native skills (`SKILL.md`), per-agent model pinning, in-process tools, hooks, cost tracking — without Salesforce-internal orchestrator coupling. |
| D2 | **The conductor is plain Python, not a workflow framework** | For a fixed linear pipeline, ~40 lines of Python beats Prefect/Dagster/Temporal/LangGraph. An agent must never be free to "skip the voiceover." |
| D3 | **Render with Remotion** (React/TSX in headless Chrome) | The sketch aesthetic lives in JS/SVG; `evolvePath()` gives stroke-by-stroke drawing; React is highly LLM-generatable. |
| D4 | **TTS behind a seam; shipped default = Kokoro** | Kokoro (82M, ONNX) runs near-real-time on Apple-Silicon CPU. `text → wav`, so switching engines is one config line. |
| D5 | **Forced alignment (WhisperX) always runs on the TTS output** | No local TTS emits word-level timestamps, and drawing must track spoken words, so alignment is mandatory and separate. |
| D6 | **Grounding is structural** | A `claim_id` threads research → story → visuals → screen; the `grounding` stage fails the run on any ungrounded fact. The one thing that separates soul-gen from tools that stitch LLM free-writing to stock footage. |
| D7 | **Improvement optimizes instructions/artifacts, not pipeline code; keep/discard on an objective score with a human anchor** | Honest reading of Karpathy `autoresearch`: `val_bpb` is a cheap objective scalar; "is this a good video?" is not, so optimize the verifiable parts and use LLM-judge as one small, spot-checked term. |
| D8 | **LLM transport behind one `LLMProvider` interface** | `sf-gateway` \| `mock` \| `anthropic-direct` is a swap, not a rewrite. |
| D9 | **Build fresh, borrow patterns** (don't fork OpenMontage) | OpenMontage's local path was broken, it's AGPL-3.0, and it lacks the on-screen `claim_id` invariant that is soul-gen's whole point. Study its decomposition; don't inherit its bugs. |
| D10 | **Research producers meet the core through a versioned artifact** | Web discovery and channel transport are volatile; `ResearchBriefDoc` is stable. The channel skill discovers/fetches sources and the explicit-source CLI freezes them. A future YouTube slash command can do the same without entering or forking the generation pipeline. |
| D11 | **Configured source sets are exhaustive** | Any non-empty top-level `sources` list (or explicit CLI override) is an evidence decision. The core uses exactly that deduplicated set and does not append a research brief. |
| D12 | **One topic, two evidence routes** | The skill sets one top-level `topic`. Non-empty `sources` skip research; an empty list triggers discovery matching that topic. This keeps the config, skill, and future channel adapter identical. |

---

## 4. Architecture: two layers

```mermaid
flowchart TB
    TOPIC["skill sets one topic"] --> ROUTE{"sources empty?"}
    ROUTE -->|"no: exhaustive set"| RBG
    ROUTE -->|"yes"| WEB["orchestrator WebSearch/WebFetch"]
    WEB --> RBG

    subgraph L2["LAYER 2 — Improvement (offline; the autoresearch analog)"]
        direction LR
        RUN["Run pipeline on eval set"] --> SCORE["Objective score<br/>+ small LLM-judge term"]
        SCORE --> DECIDE{"Better than<br/>baseline?"}
        DECIDE -->|keep| SAVE["commit ONE instruction edit<br/>(SKILL.md / prompt / config)"]
        DECIDE -->|discard| REVERT["revert"]
        SAVE --> TWEAK["propose next edit<br/>(human approves)"]
        REVERT --> TWEAK
        TWEAK --> RUN
    end

    L2 -. tunes instructions of .-> L1

    subgraph L1["LAYER 1 — Pipeline (shipped; produces ONE video)"]
        direction LR
        RBG["research_brief<br/>policy gate"] --> ING["ingest"] --> RES["research 🔵"] --> IMP["impact 🔵"] --> STO["story 🔵"]
        STO --> SH["story_heal 🔵"] --> GRD{{"grounding<br/>HARD gate"}}
        GRD --> SQ["story_quality<br/>soft gate 🔵"]
        SQ --> TTS["tts"] --> ALN["align"] --> VIS["visual_director 🔵"]
        VIS --> SB["storyboard"] --> OPT["optimize 🔵"] --> RND["render"] --> MUX["mux → final.mp4"]
        MUX --> PM["publish_metadata<br/>publish.json"]
    end

    classDef agent fill:#2d4a5e,stroke:#5b9bd5,color:#fff
    class RES,IMP,STO,SH,SQ,VIS,OPT agent
    classDef gate fill:#5e2d2d,stroke:#d55b5b,color:#fff
    class GRD gate
```

🔵 = LLM stage. `{{…}}` = the hard gate that can abort the run.

- **Layer 1** is the assembly line: one video, same stages, checkpointed and resumable. The
  per-run **`optimize`** loop lives *inside* it (a small, built self-healing step before render).
- **Layer 2** points the `autoresearch` pattern at Layer 1: run the line over a fixed eval set,
  score, and propose edits to *instruction files only*. Designed; see `docs/REFORGE-design.md`.

---

## 5. Layer 1 — the pipeline (as built)

### 5.0 Research producer and channel boundary

The `$soul-gen-channel` skill sits above the 16-stage core and sets exactly one top-level `topic`.
It then reads the top-level `sources` list: a non-empty list is exhaustive and skips discovery; an
empty list makes the orchestrator find and fetch evidence matching the topic. Only fetched URLs are
passed to `soul-gen research`, which extracts and verifies evidence and writes a versioned
`research_brief.json` whose canonical content is SHA-256 bound.

The first core stage checks whether the run has operator `--source` inputs. If it does, their
deduplicated order is authoritative and any research brief is recorded as ignored. Operator inputs
may be local PDFs or HTTP(S) URLs. Only a source-less run checks the brief's hash, topic, channel ID,
HTTPS/domain policy, cited-source count, and bullet count, then embeds the validated document in
`research_input.json`. Ingest reads that frozen copy, so an edited input cannot race a resumed run.

This artifact is the anti-corruption boundary for the future channel plugin. `config.yaml` is the
provisional channel manifest and the repo-local skill is its executable adapter today; a later
YouTube `/soul-gen reel` command preserves the same two-route contract and invokes the unchanged core. The core
does not import YouTube, Codex, search tools, or slash-command transport. See
[`docs/channel-research-design.md`](docs/channel-research-design.md) for component, sequence,
failure, and evolution diagrams.

### 5.1 The 16 stages

Every stage implements a tiny `Stage` protocol and is orchestrated by one conductor loop (§5.3).

| # | Stage | LLM? | Reads | Writes (artifact) | Role |
|---|---|:---:|---|---|---|
| 1 | `research_brief` | | `brief.json`, `research_brief.json`?, channel policy | `research_input.json` | Select one authority: exhaustive operator sources, otherwise validate/freeze research; fail closed when neither exists. |
| 2 | `ingest` | | `brief.json`, `research_input.json` | `sources.json` | Convert exhaustive operator PDFs/URLs or the frozen brief—never a union—into `SourcesDoc`. |
| 3 | `research` | ✅ | `sources.json` | `factsheet.json` | Extract + verify claims from all evidence → `c*` claims. |
| 4 | `impact` | ✅ | `factsheet.json`, `impact_input.json` | `factsheet.json` (+`k*`), `impact_sources.json` | Fetch external impact evidence → `k*` claims, append. |
| 5 | `story` | ✅ | `brief.json`, `factsheet.json` | `story.json`, `script.json` | Write the 7-beat layperson story. |
| 6 | `story_heal` | ✅* | `story.json`, `factsheet.json` | `story.json`, `script.json`, `story_heal_trace.json` | Critique/revise the story and keep its best grounded candidate. |
| 7 | `grounding` | | `script.json`, `factsheet.json`, `visuals.json`? | `grounding.json` | **HARD gate:** every fact cites a real claim, or abort. |
| 8 | `story_quality` | ✅* | `story.json`, `factsheet.json` | `story_quality.json` | **Soft gate:** is the story good for a layperson? Warn-only. |
| 9 | `tts` | | `script.json` | `voice.wav` | Kokoro synthesizes the narration audio. |
| 10 | `align` | | `script.json`, `voice.wav` | `alignment.json` | WhisperX word-level timestamps. |
| 11 | `visual_director` | ✅ | `story.json`, `factsheet.json` | `visuals.json` | Map beats → hand-drawn diagram shots. |
| 12 | `storyboard` | | `story.json`, `alignment.json`, `visuals.json`? | `storyboard.json` | Deterministically time shots to word alignment. |
| 13 | `optimize` | ✅* | `storyboard.json`, `alignment.json`? | `storyboard.json` (rewritten), `optimize_trace.json` | Self-heal the visuals: critique → improve → keep best. |
| 14 | `render` | | `storyboard.json`, `alignment.json` | `visual.mp4`, `render_input.json` | Remotion rasterizes the drawn scenes (silent). |
| 15 | `mux` | | `visual.mp4`, `voice.wav`, `alignment.json` | **`final.mp4`**, `captions.srt` | ffmpeg merges video + narration. |
| 16 | `publish_metadata` | | `final.mp4`, `brief.json`, quality artifacts | `publish.json` | Write a private, reviewable upload intent; no network side effect. |

`*` LLM only if enabled in config. `?` = optional input (read if present). `cost.json` (per-stage
tokens + USD) is written after the run.

**Note the placement of the two gates.** `grounding` (hard) sits *before* `tts` so a violation
costs nothing downstream — no audio, no render, no LLM visual work. `story_quality` (soft) sits
right after it: it can afford to run because it never aborts.

### 5.2 The claim lifecycle and the grounding contract

The single most important design element: a **`claim_id`** minted in research/impact flows forward
and is *checked* before render.

```mermaid
flowchart TB
    subgraph MINT["Minting (deterministic ids)"]
        PDF["operator PDF chunks"] --> AUTH{"operator set<br/>present?"}
        RB["research brief bullets"] --> AUTH
        AUTH -->|yes: PDFs only| EVIDENCE["SourcesDoc"]
        AUTH -->|no: brief only| EVIDENCE
        EVIDENCE -->|research producer + verifiers| C["Claims c1..cN<br/>_mint_claims(prefix='c')"]
        WEB["impact URLs"] -->|SAME ensemble, prefix='k'| K["Claims k1..kM<br/>_mint_claims(prefix='k')"]
        C --> FS[("factsheet.json<br/>c* + k* together")]
        K --> FS
    end

    FS --> STORY["story sentences<br/>{text, is_factual, claim_ids}"]
    FS --> VIS["diagram elements<br/>{params, claim_ids?}"]

    STORY --> GATE{{"grounding gate"}}
    VIS --> GATE
    FS -.valid id set.-> GATE
    GATE -->|all facts cite real ids| PASS["✅ write grounding.json"]
    GATE -->|any violation| FAIL["❌ raise GroundingError<br/>ABORT (artifacts kept)"]

    style FS fill:#3d3d1f,stroke:#d5c95b,color:#fff
    style FAIL fill:#5e2d2d,stroke:#d55b5b,color:#fff
    style PASS fill:#1f4d2d,stroke:#5bd57f,color:#fff
```

- `c*` claims come from the paper (`research`), `k*` from external impact sources (`impact`). Both
  are ordinary `Claim` objects and live together in `factsheet.json`. IDs are minted
  deterministically: `enumerate(candidate_claims, start=1)` → `c1, c2, …` / `k1, k2, …`. The prefix
  namespacing is what lets impact append without colliding with research.
- **Grounding is ID-existence-only.** It enforces exactly four things and raises `GroundingError`
  on any violation:

```mermaid
flowchart TD
    START([grounding.execute]) --> V{"factsheet has claims<br/>but story has 0<br/>factual sentences?"}
    V -->|yes| X1["violation: grounded nothing"]
    V -->|no| L1["for each factual sentence"]
    L1 --> C1{"has claim_ids?"}
    C1 -->|no| X2["violation: factual, empty claim_ids"]
    C1 -->|yes| C2{"every cited id<br/>in factsheet?"}
    C2 -->|no| X3["violation: unknown claim_id"]
    C2 -->|yes| L2["for each visual element"]
    L2 --> C3{"every element id<br/>in factsheet?"}
    C3 -->|no| X4["violation: unknown visual claim_id"]
    C3 -->|yes| OK([✅ no violations → pass])
    X1 --> RAISE([❌ raise → abort])
    X2 --> RAISE
    X3 --> RAISE
    X4 --> RAISE
    style RAISE fill:#5e2d2d,stroke:#d55b5b,color:#fff
    style OK fill:#1f4d2d,stroke:#5bd57f,color:#fff
```

- **Honest limit:** grounding checks *whether a cited id exists*, **not whether the claim's text
  actually supports the sentence** (semantic entailment). A sentence citing a real-but-irrelevant
  claim passes. Faithfulness is enforced by the prompts and the story-quality critic — it is *not*
  proven by the gate. This boundary is stated deliberately (see `docs/story-design.md §0`).

- **Grounded vs ungrounded is keyed on claim count, not file presence.** A strategy runs in
  grounded mode iff `len(factsheet.claims) ≥ 1`. The no-source path returns an empty factsheet →
  ungrounded → no `claim_ids` demanded → grounding passes trivially. This is what keeps the
  no-evidence path from dead-ending.

### 5.3 The conductor (Layer-1 control)

`src/soul_gen/conductor.py` — a plain function, not an agent. This is the entire control loop:

```python
def run_pipeline(stages, ctx, resume=True):
    executed = []
    for stage in stages:
        if resume and stage.is_complete(ctx):      # checkpoint hit → skip
            continue
        stage.execute(ctx)
        if not stage.is_complete(ctx):              # post-condition: it must have produced its artifact
            raise RuntimeError(f"stage '{stage.name}' did not produce '{stage.artifact_name}'")
        executed.append(stage.name)
    return executed
```

```mermaid
stateDiagram-v2
    [*] --> Check
    Check --> Skip: resume &amp; is_complete()
    Check --> Execute: not complete
    Execute --> Verify: execute()
    Verify --> Next: is_complete() ✅
    Verify --> Abort: still not complete ❌
    Skip --> Next
    Next --> Check: more stages
    Next --> [*]: done
    Abort --> [*]: RuntimeError
```

- **Checkpoint = "the artifact exists."** Resume skips completed stages, so an expensive research
  pass is never paid for twice. Delete an artifact to force its stage (and everything after) to
  re-run.
- **`is_complete` does double duty:** it's both the resume-skip predicate *and* the post-execute
  success check. Most stages define it as `ctx.exists(artifact_name)`. Two stages are special:
  - `impact` shares `factsheet.json` with `research`, so it can't key on that file. It keys on the
    **always-written `impact_sources.json` sidecar** — because a legitimate no-impact-source run
    adds *zero* `k*` claims yet must still count as complete. *(Keying on `k*`-presence was a bug:
    it made every source-free run abort at the conductor's post-execute check. Fixed 2026-07-12.)*
- **Failure keeps artifacts.** A stage that raises (e.g. `GroundingError`) stops the pipeline;
  everything already on disk stays, so the run is resumable after a fix.

### 5.4 Multi-model strategies (per stage)

Each creative stage runs a **strategy**, not a single model — targeted Mixture-of-Agents applied
*only where the work shape fits* (merging is wrong for facts and for code):

| Stage | Strategy | Mechanism |
|---|---|---|
| `research`, `impact` | **verify** | 1 producer extracts claims; 1–2 verifiers vote to refute each; majority-supported claims survive (`confidence = supporters / verifiers`, retained if `≥ 0.5`). |
| `story`, `visual_director` | **ensemble** | *N* drafters write independently from different angles; a strong synthesizer merges the best into one grounded output. |
| `optimize` | **critique → improve** | structural + vision critics find issues; an LLM reviser fixes them; best-scoring round wins. |

All strategies go through the one `LLMProvider` seam. `strategy: single` is always available.
The `budget` dial (§7) scales roster and ensemble width in one setting.

### 5.5 The story: a 7-beat spine

The `story` stage doesn't write flat narration — it fills a fixed **7-beat arc** designed to hold
a non-technical viewer, then flattens it to `script.json` (preserving `is_factual` + `claim_ids`)
for grounding, TTS, and alignment.

```mermaid
flowchart LR
    H["1 hook<br/>impact you feel"] --> G["2 curiosity_gap<br/>a concrete puzzle"]
    G --> V["3 villain<br/>the old way's flaw"]
    V --> R["4 reframe<br/>the ONE big idea"]
    R --> M["5 mechanism<br/>analogy pays off puzzle"]
    M --> P["6 payoff<br/>real-world impact (k*)"]
    P --> C["7 close<br/>callback + button"]
    style H fill:#1f3a4d,stroke:#5b9bd5,color:#fff
    style P fill:#1f4d2d,stroke:#5bd57f,color:#fff
    style C fill:#3d2d5e,stroke:#a678de,color:#fff
```

Design principles (full rationale in `docs/story-design.md`): lead on downstream impact not
mechanism; carry **one** running analogy through reframe→mechanism→close; end on world-scale
impact (`k*` claims) never a paper-internal benchmark. The vivid beats (hook, puzzle, analogy,
close) are `is_factual: false` and carry no claims — that's exactly what lets them be vivid while
the gate stays green.

### 5.6 The story-quality gate (soft, warn-first)

`story_quality` measures whether the story *works* for a layperson. It **never raises** — it writes
`story_quality.json` for a human / the improvement loop to act on. It splits deliberately into
free deterministic facts and paid domain-relative judgments:

```mermaid
flowchart TB
    STORY["story.json + factsheet.json"] --> DET["DETERMINISTIC (free)"]
    STORY --> LLM["LLM CRITIC (paid, optional)"]
    DET --> D1["impact-ending:<br/>payoff+close must cite a k* claim<br/>(guarded: skip if no k* exists)"]
    DET --> D2["length:<br/>words ≤ target × tolerance × wps"]
    LLM --> L1["jargon (domain-relative)"]
    LLM --> L2["analogy present + single"]
    LLM --> L3["callback closes the loop"]
    LLM --> L4["clarity for a 14-year-old"]
    D1 --> REPORT[("story_quality.json<br/>{passed, violations, critic}")]
    D2 --> REPORT
    L1 --> REPORT
    L2 --> REPORT
    L3 --> REPORT
    L4 --> REPORT
    style REPORT fill:#3d3d1f,stroke:#d5c95b,color:#fff
```

**Why the split?** Jargon is *domain-relative* (a physics paper's hard words ≠ an NLP paper's), so
a static blocklist is wrong — an LLM judges it per-run. Impact-ending and length are *facts* an LLM
would only make slower and flakier, so they're deterministic and config-derived (nothing
hardcoded: `budget = target_seconds × length_tolerance × words_per_second`).

---

## 6. How it draws (the JSON → strokes → MP4 path)

This is the visually interesting half. The LLM never emits pixels or React — it emits a small,
validated **primitive vocabulary**, and a pure TypeScript engine turns that into hand-drawn strokes.

### 6.1 Draw data flow

```mermaid
flowchart TB
    LLM["visual_director (LLM)<br/>emits VisualsDoc JSON"] --> VJ[("visuals.json<br/>shots + DiagramElements")]
    STORY[("story.json")] --> SB
    ALN[("alignment.json<br/>word timings")] --> SB
    VJ --> SB["storyboard.py<br/>shot.sentence_span → scene start/end"]
    SB --> SBJ[("storyboard.json<br/>timed Scenes")]
    SBJ --> OPT["optimize (LLM)<br/>critique → improve → keep best"]
    OPT --> SBJ
    SBJ --> RND["render.py<br/>flatten params → render_input.json"]
    RND --> REM["Remotion: SketchScene<br/>(headless Chrome)"]
    REM --> PRIM["primitives.ts<br/>{kind,params} → ordered pen strokes"]
    PRIM --> DL["DiagramLayer.tsx<br/>allocate ink-weighted draw windows"]
    DL --> DS["DrawnStroke.tsx<br/>evolvePath dash-offset per frame"]
    DS --> VMP4[("visual.mp4<br/>silent, drawn")]
    VMP4 --> MUX["mux.py: ffmpeg"]
    VOICE[("voice.wav")] --> MUX
    MUX --> FINAL[("🎬 final.mp4")]
    style FINAL fill:#1f4d2d,stroke:#5bd57f,color:#fff
    style VJ fill:#3d3d1f,stroke:#d5c95b,color:#fff
```

### 6.2 The primitive catalog

The visual director may only emit these **16 kinds** (a discriminated union on `kind`, validated by
Pydantic before it ever reaches the render engine). Field names are the exact flat camelCase keys
the TS engine reads, so a validated param serializes straight onto the wire. The catalog splits into
the original **9 ML-diagram primitives** and **7 storytelling "props"** (Track 1) added to give the
director a richer, more human visual vocabulary — actors, emphasis, connections, contrasts, and
visceral magnitude — instead of "mostly squares."

**ML-diagram primitives (9):**

| kind | key params | draws |
|---|---|---|
| `tokenRow` | `x, y, tokens[], highlightIdx?` | a row of rough boxes, one per word; optional circled cell |
| `labeledBox` | `x, y, w, h, label?, dimTag?` | one rough rectangle with a centered label + corner badge |
| `arrow` | `from, to, style, label?` | shaft + arrowhead; `dashed`=residual, `crossed`=retired |
| `dimStack` | `x, y, cells, badge?` | a vertical stack of cells (a vector's dimension) |
| **`weightedFan`** | `x, y, tokens[], focusIdx, weights?` | **self-attention**: token row + bezier arcs from the focus word to every other, thickness ∝ weight |
| `heatGrid` | `x, y, rows, cols, values[][], mask?` | an attention matrix; `mask` greys the causal upper triangle |
| `parallelHeads` | `x, y, count, mergeLabel?` | N lanes converging into a merge box (multi-head) |
| `stack` | `x, y, count, badge?, label?` | offset copies reading as repeated layers ("×6") |
| `barCompare` | `x, y, items[], highlightIdx, deltaLabel?` | horizontal bars, thicker winner, delta label |

**Storytelling props (7, Track 1):**

| kind | key params | draws | narrative role |
|---|---|---|---|
| `figure` | `x, y, pose, label?` | a person glyph (head+torso+arms+legs); `pose ∈ stand\|point\|think` | **the actor** ("a reader", "a researcher") |
| `spotlight` | `x, y, r, label?` | concentric rings + radiating ticks around a focal point | **emphasis** ("look HERE / the key insight") |
| `connector` | `x, y, dir, from/to/relLabel, from/toShape` | two self-placed nodes + an arrow between their **edges** | **a labelled relation** ("A —maps to→ B") |
| `beforeAfter` | `x, y, before/afterLabel, struck?` | two panels + a transform arrow; `struck` slashes the "before" | **contrast** ("old way ⇒ new way") |
| `enclosure` | `x, y, w, h, label?, shape` | a lasso around a region: `blob` (rounded) or `brace` (curly) | **grouping** ("these belong together") |
| `iconKit` | `x, y, icon, label?` | one of 3 hardcoded pictographs: `scale` (tradeoff), `lock` (secure), `funnel` (filter) | **a fixed concrete concept** |
| `icon` | `x, y, size?, concept, label?` | **any** concept from a ~7.4k-glyph open corpus (Tabler/Feather/Lucide), resolved to normalized polylines | **the open-set concept** — "robot", "drum", "clock", … |
| `quantityDots` | `x, y, count, cols?, compareCount?, group/compareLabel?` | `count` discrete marks in a grid; optional second group beside it | **visceral magnitude** (13 vs 83 as marks) |

> **The `icon` corpus (open-set concepts).** `iconKit` gives 3 baked-in pictographs; `icon`
> generalizes that to a searchable **~7.4k-glyph corpus** so the director can name *any* concept.
> The director writes only a `concept` string (e.g. `"drum"`); a **deterministic** resolver
> (no embeddings — `factory/resolver.py`) maps it to a corpus `slug`, and the storyboard stage
> **inlines** that glyph's normalized `0..1` polylines into the element's `paths` (self-contained,
> per DEF-0001 — the geometry travels with the element; the director never carries 7k glyphs).
> Unresolved concepts fall back to a labeled `enclosure` and are logged to `icon_misses.json`.
> The corpus is a **build artifact** regenerated from pinned npm packs via
> `cd render && npm run import-icons` (kept out of git; see README Install step 3).

> **DEF-0001 (self-containment) — the governing rule for the whole catalog.** Every primitive
> computes **all** its own pixels from *semantic* params (positions, counts, labels, enums), and
> **never** consumes a raw sub-part coordinate the LLM would have to invent. `arrow`'s `from`/`to`
> is the single deliberate exception. `weightedFan` was the origin of this rule: its old
> free-coordinate `{source, targets}` contract let arcs miss the words and land in empty canvas —
> the infamous **tangle**, the project's known visual failure mode. Keeping every primitive
> self-contained is what makes that failure class *unrepresentable*. The 7 new props were built to
> this rule from the start (e.g. `connector` places its two nodes and attaches the arrow to their
> computed edges; `quantityDots` lays out its own grid).

Two cognitive-load caps are enforced in the schema (Mayer/Sweller): any human-readable label is
**≤ 3 words**, and a scene holds **≤ 7 elements**. `quantityDots.count` (and `compareCount`) are
capped at **200** — beyond that, discrete marks stop reading as countable and belong in `barCompare`.

### 6.3 The "being-drawn" effect

The hand-drawn reveal is **dash-offset animation over ink-length-weighted sequential windows** —
*not* progressive path-appending or stroke-count tricks.

```mermaid
sequenceDiagram
    participant P as primitives.ts
    participant T as timeline.ts
    participant D as DrawnStroke.tsx
    P->>P: buildPrimitive({kind,params}) → ordered strokes
    P->>T: measure each stroke's ink length (getLength)
    T->>T: allocateWindows over [start, start+0.72·dur]<br/>back-to-back, weighted by ink length, 0.06s dwell gaps
    loop each frame
        D->>D: progress = interpolate(t, [win.start, win.end], [0,1])
        D->>D: evolvePath(progress, d) → dasharray/dashoffset
        D->>D: pen nib rides the leading edge (getPointAtLength)
    end
    Note over D: final ~28% of the scene is a "hold" so the<br/>completed diagram sits long enough to read
```

Each stroke's path `d` is frozen at prepare time; only its dash **offset** changes frame to frame,
so the ink appears to flow from pen-start to pen-end. Labels fade in over the *latter part of their
own sub-shape's* window, so words land as their box completes (not after the whole scene draws).

### 6.4 Storyboard timing

`storyboard.py` is pure and deterministic — no LLM. It turns `shot.sentence_span = [lo, hi)` into a
timed `Scene` by walking the word alignment: scene start = the first word of sentence `lo`, scene
end = the first word of the next shot (or audio end for the last). Sentence 0 is pinned to `0.0`;
zero/negative spans are nudged to keep the timeline monotonic. If `visuals.json` is absent
(skeleton path), it degrades to one caption-only scene spanning the whole audio.

### 6.5 Render + mux

- **render.py** flattens each nested `DiagramElement` (`{…, params:{kind,…}}`) to the flat shape the
  TS engine reads (`{…, kind, x, y, …}`, `ArrowP.frm` → wire key `from`), writes `render_input.json`
  (`fps=30`, `1080×1920` vertical reel — from `cfg.video.width/height`, scenes, word timings), and invokes
  `npx remotion render src/index.ts SketchScene visual.mp4 --props=render_input.json`.
- **mux.py** runs `ffmpeg -i visual.mp4 -i voice.wav -c:v copy -c:a aac -map 0:v:0 -map 1:a:0
  -shortest final.mp4`, and writes `captions.srt` as an accessibility sidecar (not burned in;
  Remotion already draws on-screen captions).

**Fit-to-viewport (the reel canvas).** The director authors in a nominal safe area
(`SAFE_AREA = [64,120]–[1016,1800]`), but those are **pre-fit authoring coordinates** — they do *not*
place final pixels. `DiagramLayer` computes the bounding box of every stroke + label in a scene and
`fitTransform` (`fit.ts`) re-centers and rescales it to fill the frame (up to `FIT_MAX_SCALE=2.2`),
so a sparse drawing never sits tiny in a corner of the tall 9:16 canvas. Crucially, the fit reserves
a **bottom caption band** (`CAPTION_BAND ≈ 173px = caption bottom 120 + fontSize 34·1.2 + pad`) so a
tall/height-limited scene can never scale its ink or labels down behind the running caption — both
would otherwise become unreadable. This band-reserve is what makes an arbitrarily tall column (e.g. a
24-row `quantityDots`) sit cleanly *above* the caption.

### 6.6 Voice (TTS delivery)

The narrator is **KokoroTTS** (82M, ONNX, local). Two design choices make it sound human rather than
robotic, both behind the `text → wav` seam so nothing downstream changes:

- **Voice blend.** The shipped default is not a stock voice but a weight-normalized element-wise
  average of two voices' `(510,1,256)` style arrays — `af_heart` (0.6, warmth) + `af_bella`
  (0.4, clarity) — yielding one custom timbre. `config.tts` takes **either** a `blend` list **or** a
  single `voice` name (not both); every voice name is validated against the model at startup
  (`KokoroTTS.from_config`), so a typo fails loud rather than silently falling back.
- **Per-sentence prosody.** A calm base rate (`speed 0.90` — Kokoro drones below 0.85, rushes above
  1.15) plus an inter-sentence "think" pause (`pause 0.5s`, longer after `?`/`!`). Each
  `ScriptSentence` may override its own `speed` and `pause_after` (both schema-bounded:
  speed ∈ [0.85, 1.15], pause ∈ [0, 3.0]) so an author can slow a key line or hold a beat. Sentence
  splitting is decimal-aware (won't break "3.5 billion" into two sentences).

### 6.7 YouTube delivery boundary

`publish_metadata` records a versioned intent after mux. The separate `soul-gen publish` command
re-evaluates grounding, story quality, and the configured optimize score, then constructs a redacted
YouTube Data API request. It is dry-run-only unless a human passes `--confirm`; the live path stages
`privacyStatus=private`. `channel.publish` in `config.yaml` decides whether the video remains a manual private draft or
receives a future `publishAt` from the next unclaimed timezone-aware slot; even scheduled release
cannot bypass `--confirm`. `--force` can accept quality blockers but cannot bypass confirmation or
asset integrity. Credentials and the append-only success ledger live under `~/.soul-gen/`, never in
the repository. See [`docs/youtube-publish-design.md`](docs/youtube-publish-design.md) for the
component diagram, upload sequence, credential flow, threat model, and rollback plan.

---

## 7. Configuration surface (`config.yaml`)

```mermaid
flowchart LR
    CH["channel<br/>identity + research + publish"] --> RP["research policy"]
    CH --> PP["publish policy"]
    B["budget: max"] -->|expands to| P["per-stage strategies"]
    P --> RS["research/impact:<br/>verify · opus producer<br/>+ 2 sonnet verifiers"]
    P --> SC["story/visual_director:<br/>ensemble · opus+sonnet+sonnet<br/>→ opus synth"]
    O["explicit llm.stages.*"] -.overrides (raw wins).-> P
    style B fill:#3d2d5e,stroke:#a678de,color:#fff
    style CH fill:#3d3d1f,stroke:#d5c95b,color:#fff
    style O fill:#5e2d2d,stroke:#d55b5b,color:#fff
```

One `budget` dial (`cheap | balanced | quality | max`) expands into the per-stage model roster;
`impact` always mirrors `research`, `visual_director` always mirrors `story`. **Any explicit
`llm.stages.*` key overrides the preset** — and a *partial* override silently shadows it (a trap
that has bitten this project: a stray sonnet override once shadowed a `max` budget), which is why
the shipped `config.yaml` leaves `stages` unset.

| Section | Key | Shipped | Meaning |
|---|---|---|---|
| `llm` | `provider` | `sf-gateway` | `sf-gateway` \| `mock` \| `anthropic-direct` |
| `video` | `target_seconds` / `tolerance_seconds` | `60` / `15` | target length + allowed drift |
| `video` | `width` / `height` / `fps` | `1080` / `1920` / `30` | **vertical 9:16 reel** — full-screen on a phone |
| `tts` | `blend` / `voice` / `speed` / `pause` | `af_heart·0.6 + af_bella·0.4` / — / `0.90` / `0.5` | narrator timbre + delivery (set **either** `blend` or `voice`) |
| `optimize` | `enabled` / `max_rounds` | `true` / `5` | self-heal loop; best round wins |
| `optimize` | `vision` / `llm_improve` | `true` / `true` | see-the-frames critic + LLM reviser |
| `cost` | `max_usd_per_video` / `on_exceed` | `25` / `warn` | runtime spend guard (`abort`\|`downgrade`\|`warn`) |
| `quality` | `words_per_second` / `length_tolerance` | `2.5` / `1.4` | derive the length budget |
| `quality` | `impact_claim_prefixes` / `llm_judge` | `["k"]` / `true` | which prefix = impact; run the LLM critic |
| root | `topic` / `sources` | `""` / `[]` | skill-set topic; exhaustive sources or empty research trigger |
| `research` | `required` / `min_sources` / `min_bullets` | `true` / `2` / `4` | fail-closed evidence floor above ingest |
| `research` | `allowed_domains` / `max_chars_per_source` | `[]` / `20000` | optional hostname allow-list + model-context bound |
| `channel.publish` | `auto_publish` / `schedule` | `false` / `Asia/Kolkata @ 10:00` | private draft or confirmed scheduled release |

**`budget` vs `cost` are different controls:** `budget` chooses *how ambitious a run to attempt*;
`cost` *enforces a spend limit at runtime* regardless. The `max` shipped config sets a generous
`$25` ceiling with `on_exceed: warn` (never abort mid-run) because for a best-quality run, cost is
not the constraint.

---

## 8. The "being-drawn" effect and the deferred hand

There is **no mature OSS library** for the literal "hand follows the pen" effect in any language;
every whiteboard project uses a mask-reveal + hand-PNG workaround. So:

- **Shipped:** the reveal *without* the hand (`evolvePath` dash-offset, §6.3). This already reads as
  "being drawn" and de-risked the whole pipeline.
- **Deferred:** a `<DrawingHand>` overlay whose transform follows `getPointAtLength(path, progress)`,
  with a no-hand fallback.

---

## 9. Layer 2 — improvement

### 9.1 The inner `optimize` loop (built)

Runs *inside* Layer 1, between `storyboard` and `render`, so the final video draws the *optimized*
geometry:

```mermaid
flowchart LR
    SB["storyboard.json"] --> CRIT["critique<br/>structural + vision (render frames)"]
    CRIT --> SCORE{"score ≥ bar<br/>or rounds left?"}
    SCORE -->|improve| IMP["LLM reviser fixes<br/>overlap / clutter / clarity"]
    IMP --> CRIT
    SCORE -->|done| BEST["keep best-scoring round<br/>→ rewrite storyboard.json"]
    style BEST fill:#1f4d2d,stroke:#5bd57f,color:#fff
```

The vision critic actually *renders sample frames and looks at them* through a vision model — the
round-trip-proven gateway path. Best-round-wins, so more rounds can only help.

The **structural critic** (`optimize/structural.py`) is the free, deterministic half — pure, no
LLM, no IO — run every round *before* the paid vision pass. Its bounding boxes mirror the real
`primitives.ts` geometry, so a box that reads as off-canvas here really clips in the frame. It
flags:

- **per-scene** — `off_canvas` (geometry outside the safe area), `overlap` (two boxes substantially
  intersect), `ungrounded_number` (an on-screen statistic with no `claim_id`), `ink_over_budget`
  (more strokes than can be hand-drawn in the scene's time).
- **whole-storyboard vocabulary restraint** — the *"same drawing every scene"* defect the inner
  loop can't see, because it only rearranges *within* a scene. `overused_kind` fires when a
  distinctive kind carries too many scenes (>½ for content kinds, a stricter >⅓ for loud accents
  like `spotlight`; structural glue `arrow`/`connector` and neutral containers are exempt), and
  `kind_monoculture` fires when one kind is >40 % of *all* elements. On the CTM run this correctly
  flagged `icon appears in 8/9 scenes (89 %)`, pushing the reviser toward a wider vocabulary.

### 9.2 The outer loop (designed — REFORGE)

The offline `autoresearch` analog: run the pipeline over a fixed eval set, score on a composite
**objective** metric (`grounding = 1.0` is a hard gate; duration-in-band, coverage, A/V sync, WER
are verifiable; LLM-judge is one small, human-spot-checked term), propose **one** edit to **one**
instruction file (a `SKILL.md`, a prompt, or a config knob), keep iff the mean score improved and
no hard gate regressed, else revert. Full plan in `docs/REFORGE-design.md`. The discipline: it
tunes *instructions*, never pipeline code, and a human approves each edit.

---

## 10. Repository layout

```
soul-gen/
  config.yaml                    # provisional channel manifest + generation policy
  pdfs/                          # input source PDFs
  src/soul_gen/
    __main__.py                  # CLI + build_generate_pipeline / build_skeleton_pipeline
    conductor.py                 # the ~15-line run loop + resume
    schemas.py                   # Pydantic contracts for artifacts, research brief + 17 primitives
    config.py                    # ChannelConfig, budget presets, stage/quality policy
    research_cli.py              # explicit-source research producer adapter
    research_brief.py            # versioned/hash-bound producer-consumer contract
    llm.py / llm_gateway.py      # LLMProvider seam (sf-gateway | mock | anthropic-direct)
    cost.py                      # CostTracker + price table + spend guard
    stages/                      # one file per stage (research_brief…publish_metadata)
    strategies/                  # research/story/visual strategy runners (ensemble/verify)
    quality/                     # story_quality.py (deterministic) + story_critic.py (LLM)
    optimize/                    # the inner self-heal loop (critique/vision/improve/stage)
    publish/                     # publish contract, quality gate, YouTube REST client, ledger
    integrations/                # tts_kokoro.py, fetch_web.py
    tools/                       # fetch_models.py (Kokoro + NLTK downloads)
  skills/                        # SKILL.md instruction files (the v2-tunable surface)
    research/  write-narration/  visual-director/
  render/                        # Remotion project (Node/React) — subprocess only
    src/lib/primitives.ts        # {kind,params} → strokes (the draw vocabulary)
    src/components/DiagramLayer.tsx, DrawnStroke.tsx
    src/lib/timeline.ts          # ink-weighted draw-window allocation
  fixtures/                      # skeleton_{script,storyboard}.json for the walking skeleton
  runs/                          # gitignored outputs: runs/<run-id>/...
  docs/                          # story-design.md, REFORGE-design.md, DEFECTS.md
  tests/                         # pytest (fast + @e2e); render/ has its own TS tests
```

---

## 11. Testing strategy

```mermaid
flowchart LR
    U["unit + strategy tests<br/>(mock LLM, canned JSON)"] --> G["grounding tests<br/>(bogus claim_id must fail)"]
    G --> ME["full mock E2E<br/>(content contracts, no network/binaries)"]
    ME --> E2E["@e2e skeleton<br/>(real Kokoro + Remotion + ffmpeg → mp4)"]
    style U fill:#1f3a4d,stroke:#5b9bd5,color:#fff
    style E2E fill:#1f4d2d,stroke:#5bd57f,color:#fff
```

1. **Unit + strategy tests** with a mocked `LLMProvider` — validate each artifact against its schema,
   the claim_id invariant, resume/checkpoint behavior, and the ensemble/verify logic.
2. **Grounding tests** — inject an on-screen claim with a bogus `claim_id`; the gate must fail it.
3. **Full mock E2E** (`test_generate_mock_e2e.py`) — every LLM + deterministic stage in pipeline
   order with a mock provider; asserts `k*` claims land, grounding passes, and storyboard scenes are
   timed and structured. TTS/align are the only heavy seams, seeded directly.
4. **One `@e2e` skeleton test** — real Kokoro + Remotion + ffmpeg produce a non-trivial MP4.

Commands: `uv run pytest -m 'not e2e'` (fast), `uv run pytest` (full), `cd render && node
run-ts-tests.mjs` (TS). The `e2e` marker is excluded by default via `addopts`.

---

## 12. Honest risks and open issues

| Risk | Severity | Mitigation / status |
|---|---|---|
| **Polyglot stack** (Python + Node/Remotion) | Med | Isolate Remotion under `render/`, invoke as subprocess with a typed contract; never import across the boundary. |
| **`weightedFan` renders as a tangle** (DEF-0001) | **the known visual failure mode** | Fixed by making the primitive self-contained (§6.2); keep it that way. A structural auditor flags degenerate geometry. |
| **Grounding is ID-existence-only, not semantic** | Med | Stated honestly (§5.2); prompts + the story-quality critic mitigate paraphrase drift. True entailment (an NLI pass) is a separate, larger piece. |
| **LLM authoring valid visuals reliably** | Med | Constrain to the 17-primitive DSL with schema validation + retry; the optimize loop repairs clutter. |
| **A/V sync** (drawing tracks narration) | Med | The `align` stage feeds real word timings into deterministic storyboard timing. |
| **Arrow labels can overlap marks** (DEF-0002) | Low | Open; minor cosmetic issue in `primitives.ts` arrow labeling. |
| **Remotion license** for large for-profit orgs | Low | Fine for solo/personal use; the render stage is behind a seam if a swap is ever needed. |

---

## 13. Reusable prior art (borrowed, not depended on)

- **`karpathy/autoresearch`** (MIT) — the Layer-2 loop pattern (fixed budget, objective metric, edit-the-instructions).
- **`paper2video`** (Apache-2.0) — closest "PDF → research → script → narrated explainer" decomposition.
- **`video-layer-skill`** / **`claude-skill-whiteboard-explainer`** (MIT) — the mask-reveal + hand-PNG whiteboard technique and Whisper word-sync (reference for §8 and the future hand overlay).
- **`short-video-maker`** (MIT) — Kokoro → Whisper → Remotion wiring reference.
```

---

## 14. v2 — Rich themed visuals (Phase A built)

v1's weakness was visual: monochrome ink, one static diagram per shot. v2 adds
colour, real photographs, scene composition and motion, organised around
**themes**. Phase A (the render layer) is built and renders end to end from a
schema-validated fixture; the 16-stage pipeline that feeds it is not yet built.

### 14.1 New decisions

- **D13 — a theme is content identity *and* visual skin in one file.**
  `themes/<id>.yaml`, a small diff over `themes/_base.yaml`. `identity` feeds
  prompts, story and publish; `skin` feeds the renderer. One key in
  `config.yaml` selects it, and stage 1 freezes it to `theme_resolved.json` so
  editing a theme mid-run cannot race a resumed run.

- **D14 (DEF-0003) — the director emits colour *roles*, never hex.** A hex
  literal from the LLM is a schema validation error. Hex is exactly "a raw
  value the LLM would have to invent"; inventing it produces the colour analog
  of the tangle — mud, clash, illegible ink. Twelve roles, mapped to the 7-beat
  spine so they are guessable: `neutral subject villain hero emphasis quantity
  contrastA contrastB muted accent surface warning`.

  Scarcity is structural, not hoped-for — the colour analog of the ≤7-element
  cap, enforced by Pydantic: **≤3 non-neutral roles per scene, ≤1 `emphasis`**.
  Sub-part roles are semantically named (`beforeAfter.beforeRole`,
  `barCompare.highlightRole`), never indices. `arrow.role` **defaults from its
  existing `style` enum** (`crossed`→villain, `dashed`→muted): richness for
  free, zero extra burden on the LLM.

  Every role resolves to a **triple** `{ink, fill, label}`, not one hex. `fill`
  derives from `ink` at `fillAlpha`, which halves the palette surface and
  guarantees harmony; `label` is the contrast-guaranteed variant.

- **D15 — scene templates escalate DEF-0001 from primitive to composition.**
  The director picks a *name* from ~10 archetypes and the template computes
  every position. The LLM's degrees of freedom go **down** while richness goes
  **up** — this *reduces* the §12 "LLM authors valid visuals" risk rather than
  aggravating it.

- **D16 — a generated image may never assert a fact.** A diffusion model's
  picture is not evidence, and not-lying is this project's differentiator.

- **DEF-0004 (asset provenance)** — every accepted asset records license,
  attribution, sourceUrl and sha256, against a hard allow-list. Attribution
  must reach `publish.json`'s description. Default and only wired provider is
  operator-curated `assets/local/` with `.license.yaml` sidecars.

### 14.2 Validation moved earlier

Legibility is enforced at **theme-load time, in Python, before any LLM spend** —
the same philosophy that puts grounding before tts:

- APCA `Lc ≥ 60` for every label on its ground (`≥45` for thin strokes).
- ΔE00 ≥ 12 between opposed roles.
- Colour-blind simulation (protanopia/deuteranopia/tritanopia): if `villain`
  and `hero` collapse, the load **fails** unless the theme declares
  `cvdSafeBy: texture`, an explicit and reviewable escape hatch.

This is not theoretical. The first hand-authored `neon-lab` palette failed all
three checks: `muted` ink was invisible on dark slate, and blue/pink
`contrastA`/`contrastB` collapsed under protanopia (ΔE 8.3). Blue vs warm amber
holds ΔE ≥ 43 across all three simulations.

### 14.3 Catalog: 17 → 22 primitives

(The v1 prose was internally inconsistent — §6.2 said "16 kinds" but listed
9 + 8 = 17, while §10 and §12 said 17. It is 17 in v1, 22 in v2.)

New: **`photo`**, **`illustration`**, **`counter`**, **`timelineTrack`**,
**`kineticText`**.

Assets obey DEF-0001 *harder* than the ink primitives: the director writes a
`subject` (≤6 words) and an anchor box, never a pixel; `assetRef` is minted by
a stage. **`annotate`** — ink drawn on top of a photo — positions its marks in
**0..1 normalised image space**, which is what makes "circle the thing in the
upper-left" expressible without inventing a coordinate inside someone else's
picture, and resolution-independent by construction.

Every asset carries a mandatory `fallback: DiagramElement`. On fetch, license
or budget failure the element is rewritten to ink and logged to
`asset_misses.json` — mirroring the existing `icon` → `enclosure` +
`icon_misses.json` pattern exactly. **Adding photos cannot make the pipeline
less reliable than v1.**

`kineticText` is capped at 6 words rather than 3, a documented exception: it
*replaces* narration on screen rather than annotating a shape.

### 14.4 Scene composition

"One drawn diagram per shot" becomes "one *scene composition* per shot".
`DiagramLayer` is now one layer of eight under `SceneRoot`:

`GroundLayer → ParallaxLayer → AssetLayer → DiagramLayer → AnnotationLayer →
TypographyLayer → CaptionBand → ChromeLayer`

Camera (`pushIn|pullOut|panTo|whipTo`, scaled by one theme dial
`cameraIntensity`, where `0` is an accessibility mode) moves
Ground/Asset/Diagram but **never** `CaptionBand` or `ChromeLayer` — those must
stay pinned and legible. That requirement is the whole reason the layers split.

**`fit.ts` change (explicit convention break):** fit runs **per zone** instead
of once per scene. `zone: safe` is the default and is bit-for-bit v1's maths,
so the change is additive and regression-testable. Justification: joint-fitting
a background photo and foreground ink either shrinks the ink or crops the
photo. The `CAPTION_BAND` reservation stays absolute for anything with a label.

The fit bbox includes **label extents, not just strokes** — fitting on strokes
alone scales a chart until its own value labels run off-canvas, and the numbers
are the point of a chart.

### 14.5 Ink blend mode follows the ground

`mix-blend-mode: multiply` is what makes coloured ink sit *in* the paper —
texture shows through the stroke, so it reads as ink rather than flat vector
clip-art. But multiply can only darken: on a dark ground, light ink becomes
invisible. Dark themes use `screen`, chosen from the ground's Rec. 709
luminance. Annotations over a photo use neither — they must stay readable over
arbitrary imagery.

### 14.6 Retention devices, each with a detector

A device nobody measures rots. Each is generated by a named stage, rendered by
a named component, and scored by a rule in `optimize/structural.py` — all
deterministic, free, and computable from `storyboard.json` alone, so an
obviously-broken storyboard never reaches a render.

| device | rule |
|---|---|
| hook ≤3s, content on frame 1 | `retention.hook_slow`, `retention.hook_weak` |
| visual state change ≤2.5s | `retention.interrupt_gap`, `template.template_repeat` |
| open loops that close | `retention.unclosed_loop` |
| b-roll never over a number | `asset.broll_over_data`, `asset.broll_starved` |
| payoff numbers shown, not narrated | `retention.unvisualized_payoff` |
| colour stays scarce | `color.emphasis_overuse`, `color.role_monoculture`, `color.color_without_contrast` |
| variety | `template.template_monoculture`, `overused_kind`, `kind_monoculture` |

The existing `off_canvas` rule **must become zone-aware** — a `fullBleed` asset
is not off-canvas.

### 14.7 Pipeline: 16 → 19 stages

Two new stages plus a second gate, all **after** `visual_director` (assets
depend on `visuals.json`) and all **before** any render:

`… 11 visual_director → 12 asset_plan → 13 asset_fetch → 14 asset_grounding →
15 storyboard → 16 optimize → 17 render → 18 mux → 19 publish_metadata`

- **`asset_plan`** (LLM, cheap): `subject` → fetchable request; dedupes
  identical subjects across scenes for cost *and* visual consistency; enforces
  `max_photos_per_video`, downgrading excess to ink fallback.
- **`asset_fetch`** (mechanical): resolve, license-gate, cache, bake
  treatments. Split from planning so a network failure resumes without
  re-paying for the plan — the conductor's whole value proposition.
- **`asset_grounding`** (second hard gate): an asserting asset must cite; its
  claim ids must exist; a generated asset may never assert. Reuses
  `grounding.py`'s violation machinery and `GroundingError`, so the failure
  mode is identical.

**Why a second gate rather than moving the first:** the stage-7 gate cannot
check assets, because assets depend on `visuals.json`, which depends on the
story. Moving asset work before tts would mean paying for image fetching before
knowing the story is groundable. The narrow gate right after fetch still
satisfies the actual principle — *no render has happened*.

### 14.8 Render-cost invariants

The optimize loop re-renders repeatedly, so per-frame cost multiplies:

- Photo treatments (duotone, halftone, torn alpha) are baked **once at fetch
  time** by Pillow, never as per-frame CSS filters.
- Textures are static seeded SVG, not runtime shaders.
- **rough.js must be seeded and memoised on geometry, never on frame.** It
  re-rolls its randomness on every call; rebuilding per frame makes every line
  boil violently. This is the single easiest way to destroy the aesthetic.
- The asset cache is content-addressed *outside* the run dir with a
  request-keyed index, so the same subject yields the same picture across runs.
  Without it every optimize round could fetch a different photo and the score
  would be measuring noise.

### 14.9 What Phase A actually built

`render/` renders end to end from `fixtures/storyboard.rich.json` — a 58s,
7-beat, 14-element storyboard exercising every template, photo annotation,
counters, kinetic text and camera — under two themes (`neon-lab`,
`ink-and-paper`). The monochrome theme is the **identity case** of the colour
system, not a special path, which is what makes v1 a regression baseline.

Also built: `theme.py` (+ APCA/ΔE/CVD gates), `schemas.py` (22-kind
discriminated union), `color.py`, `icons.py` (a 6,552-glyph corpus imported
from Tabler/Lucide/Feather to normalised polylines, so an icon is *drawn on* by
the same pen as everything else), `optimize/structural.py`, and 21 tests
including a Python↔TypeScript theme contract test — the only thing standing
between the two `ThemeSkin` definitions and silent drift.

**Not built:** stages 1–19, TTS, alignment, mux (no `ffmpeg` on this machine),
the vision critic, and the CC/generated asset providers (designed, stubbed).
