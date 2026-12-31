#!/usr/bin/env bash
# Build and render a story end to end:  ./scripts/render_story.sh little-cloud
#
# Finished videos land in videos/ (kept), not render/out/ (build scratch,
# gitignored). The MP4 is the deliverable; out/ is where Remotion works.
set -euo pipefail

STORY="${1:?usage: render_story.sh <story-id> [--draft]}"
DRAFT=""
[[ "${2:-}" == "--draft" ]] && DRAFT="--draft"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PATH="$HOME/.local/bin:/opt/homebrew/bin:$PATH"

cd "$ROOT"
uv run python scripts/build_story.py "$STORY" $DRAFT

mkdir -p videos
cd render
OUTNAME="${STORY}"
[[ -n "$DRAFT" ]] && OUTNAME="DRAFT-${STORY}"
npx remotion render src/index.ts Story "../videos/${OUTNAME}.mp4" \
  --props="../fixtures/story.${STORY}.json" --log=error

cd "$ROOT"

# Loudness-normalize the narration to the -16 LUFS that streaming platforms
# target. Remotion muxes the raw wav, and a story with long deliberate silences
# lands well below that -- quiet enough that people report "there is no voice".
TMP="videos/.${OUTNAME}.norm.mp4"
ffmpeg -y -v error -i "videos/${OUTNAME}.mp4" \
  -af loudnorm=I=-16:TP=-1.5:LRA=11 \
  -c:v copy -c:a aac -b:a 192k "$TMP"
mv "$TMP" "videos/${OUTNAME}.mp4"

ls -lh "videos/${OUTNAME}.mp4"
ffprobe -v error -show_entries stream=codec_type,codec_name,duration \
  -of csv=p=0 "videos/${OUTNAME}.mp4"
echo -n "loudness: "
ffmpeg -v info -i "videos/${OUTNAME}.mp4" -af volumedetect -f null - 2>&1 \
  | grep -E "mean_volume|max_volume" | tr "\n" " "
echo
