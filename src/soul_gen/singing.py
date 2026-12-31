"""Turn spoken TTS into a sung line by re-pitching it onto a melody.

STATUS: TRIED AND REJECTED. Kept for the record, not wired into the pipeline.

The idea was sound on paper -- WORLD decomposes audio into F0, spectral
envelope, and aperiodicity, so replacing the F0 contour with a melody should
keep the words and change the tune. It does exactly that, and the pitches are
verifiably correct. It still does not sound sung.

What was tested, and what each fixed without fixing the result:

  * aperiodicity suppression on voiced frames (removed a breathy ghost)
  * formant correction, warping the envelope with the pitch (standard fix for
    large shifts; did not remove the artifact)
  * auto-transposing the melody onto the speaker's own pitch, so excursion
    dropped from +11 to +/-5 semitones (small shifts alone were clean, so this
    should have helped, and did not)
  * pitch smoothing within voiced runs (cut abrupt jumps 14% -> 5%)
  * interpolated rather than repeated frames when stretching vowels (repetition
    creates a periodic buzz; interpolation removed that specific buzz)

Every one of those was a real defect and a real improvement in isolation. The
output remained obviously synthetic. The conclusion is that singing differs
from speech in more than pitch and duration -- voice quality, register, and
articulation all change -- and a speech vocoder cannot manufacture that.

If singing is needed, the realistic options are a genuine singing synthesizer
(DiffSinger via OpenUtau: English/Japanese/Chinese, non-commercial voicebanks,
GUI-driven so it does not automate) or a recorded human. For Hindi, no local
singing model exists at all.

The pipeline uses expressive SPOKEN narration instead, which is also what the
evidence favours: songs help attention but tend to lose to speech for word
learning at first encoding.
"""

from __future__ import annotations

import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np

SAMPLE_RATE = 24000
FRAME_MS = 5.0

# Scientific pitch: A4 = 440 Hz, MIDI 69.
_NOTE_BASE = {"c": 0, "d": 2, "e": 4, "f": 5, "g": 7, "a": 9, "b": 11}


def note_to_hz(name: str) -> float:
    """'C4' / 'F#4' / 'Bb3' -> Hz. Also accepts a bare number as Hz."""
    s = name.strip()
    try:
        return float(s)
    except ValueError:
        pass
    letter = s[0].lower()
    if letter not in _NOTE_BASE:
        raise ValueError(f"not a note: {name!r}")
    i = 1
    semis = _NOTE_BASE[letter]
    while i < len(s) and s[i] in "#b♯♭":
        semis += 1 if s[i] in "#♯" else -1
        i += 1
    octave = int(s[i:])
    midi = (octave + 1) * 12 + semis
    return 440.0 * (2 ** ((midi - 69) / 12))


@dataclass
class Note:
    """One note of a melody: a pitch and how many beats it lasts.

    `syllables` says how many of the line's syllables this note carries, so a
    melody can hold one word across two notes or squeeze two onto one.
    """
    pitch: str
    beats: float = 1.0
    syllables: int = 1


def _read_wav(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path)) as w:
        sr = w.getframerate()
        n = w.getnframes()
        raw = np.frombuffer(w.readframes(n), dtype=np.int16)
        if w.getnchannels() == 2:
            raw = raw.reshape(-1, 2).mean(axis=1)
    return raw.astype(np.float64) / 32768.0, sr


def _write_wav(path: Path, audio: np.ndarray, sr: int) -> None:
    peak = float(np.max(np.abs(audio))) if audio.size else 0.0
    if peak > 0:
        audio = audio / peak * 0.94
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(audio, -1, 1) * 32767).astype(np.int16).tobytes())


def _voiced_runs(f0: np.ndarray) -> list[tuple[int, int]]:
    """Contiguous runs of voiced frames."""
    runs, start = [], None
    for i, v in enumerate(f0 > 0):
        if v and start is None:
            start = i
        elif not v and start is not None:
            if i - start >= 3:      # ignore specks
                runs.append((start, i))
            start = None
    if start is not None and len(f0) - start >= 3:
        runs.append((start, len(f0)))
    return runs


def _syllables(f0: np.ndarray, energy: np.ndarray, want: int) -> list[tuple[int, int]]:
    """Split voiced audio into `want` syllable-sized spans.

    Voiced runs are NOT syllables. A phrase like "how I wonder what you are"
    has no unvoiced consonant between any two words, so it is a single 1.5s
    voiced run -- and treating runs as syllables collapses the whole line onto
    one note. So: find runs first, then subdivide the long ones at energy dips,
    which is where one syllable's vowel gives way to the next.
    """
    runs = _voiced_runs(f0)
    if not runs:
        return []
    if len(runs) >= want:
        return runs

    # Split the longest run repeatedly until we have enough pieces.
    segs = list(runs)
    while len(segs) < want:
        i = max(range(len(segs)), key=lambda k: segs[k][1] - segs[k][0])
        lo, hi = segs[i]
        if hi - lo < 8:          # too short to divide meaningfully
            break
        # cut at the quietest interior frame, away from the edges
        pad = max(3, (hi - lo) // 6)
        window = energy[lo + pad: hi - pad]
        if window.size == 0:
            break
        cut = lo + pad + int(np.argmin(window))
        segs[i:i + 1] = [(lo, cut), (cut, hi)]
    return segs


def transpose_to_voice(notes: list[Note], speaking_hz: float) -> list[Note]:
    """Shift a melody in whole semitones so its centre sits on the speaker's
    pitch. Intervals are untouched, so the tune is identical -- only the key
    changes, which is exactly what a singer does to fit their range."""
    hz = [note_to_hz(n.pitch) for n in notes]
    centre = float(np.exp(np.mean(np.log(hz))))
    shift = round(12 * np.log2(speaking_hz / centre))
    if shift == 0:
        return notes
    r = 2 ** (shift / 12)
    return [
        Note(pitch=f"{note_to_hz(n.pitch) * r:.3f}", beats=n.beats, syllables=n.syllables)
        for n in notes
    ]


def _melody_contour(
    n_frames: int,
    segs: list[tuple[int, int]],
    notes: list[Note],
    bpm: float,
    vibrato_hz: float,
    vibrato_cents: float,
    portamento_frames: int,
) -> np.ndarray:
    """Build the target F0 curve: one note per syllable group, with slides
    between notes and vibrato on the sustained part of long notes."""
    target = np.zeros(n_frames)

    # Distribute voiced segments across notes by each note's syllable count.
    groups: list[list[tuple[int, int]]] = []
    idx = 0
    for note in notes:
        take = max(1, note.syllables)
        groups.append(segs[idx: idx + take])
        idx += take
    # any leftover syllables ride the last note rather than going silent
    if idx < len(segs) and groups:
        groups[-1].extend(segs[idx:])

    prev_hz = None
    for note, group in zip(notes, groups):
        if not group:
            continue
        hz = note_to_hz(note.pitch)
        lo, hi = group[0][0], group[-1][1]
        span = hi - lo
        if span <= 0:
            continue

        curve = np.full(span, hz, dtype=np.float64)

        # portamento: slide up from the previous note rather than jumping
        if prev_hz is not None and portamento_frames > 0:
            k = min(portamento_frames, span)
            curve[:k] = np.geomspace(prev_hz, hz, k)

        # vibrato over the sustained tail, ramped in so it is not immediate
        if vibrato_cents > 0 and span > 12:
            t = np.arange(span) * (FRAME_MS / 1000.0)
            ramp = np.clip((np.arange(span) - span * 0.35) / max(1, span * 0.4), 0, 1)
            cents = vibrato_cents * ramp * np.sin(2 * np.pi * vibrato_hz * t)
            curve = curve * (2 ** (cents / 1200.0))

        target[lo:hi] = curve
        prev_hz = hz

    return target


def sing(
    speech_wav: Path,
    notes: list[Note],
    out_wav: Path,
    bpm: float = 100.0,
    vibrato_hz: float = 5.0,
    vibrato_cents: float = 28.0,
    portamento_ms: float = 45.0,
    sustain: float = 1.0,
    breathiness: float = 0.35,
    auto_transpose: bool = True,
) -> float:
    """Re-pitch a spoken line onto `notes`. Returns the output duration.

    `sustain` stretches voiced frames toward their note length; 1.0 means full
    note length, 0 means keep the original speech timing. Stretching vowels is
    most of what separates a sung line from a spoken one.

    `breathiness` scales the noise component on sustained vowels. Speech is
    breathy -- around 0.75 aperiodicity in the high band -- and holding that
    noise across a long note resynthesizes it as an audible whispery second
    voice under the pitch. Singers sustain vowels far more tonally, so this
    pulls the noise down toward that.

    `auto_transpose` is the important one. WORLD holds the vocal-tract envelope
    fixed while F0 moves, so a large shift leaves the formants stranded and the
    result gains an obvious doubled/ghost timbre. Listening tests put the clean
    limit at roughly half an octave. Transposing the melody so its centre lands
    ON the speaking pitch keeps every note inside that window -- Twinkle drops
    from +11 semitones of excursion to +/-5 -- without changing the tune, since
    a whole-octave-agnostic shift preserves every interval.
    """
    import pyworld

    x, sr = _read_wav(speech_wav)
    if x.size == 0:
        raise ValueError(f"empty audio: {speech_wav}")

    f0, t = pyworld.harvest(x, sr, frame_period=FRAME_MS)
    f0 = pyworld.stonemask(x, f0, t, sr)
    sp = pyworld.cheaptrick(x, f0, t, sr)
    ap = pyworld.d4c(x, f0, t, sr)

    # frame energy, used to find syllable boundaries inside a long voiced run
    hop = int(sr * FRAME_MS / 1000)
    energy = np.array([
        float(np.sqrt((x[i * hop:(i + 1) * hop] ** 2).mean() + 1e-12))
        for i in range(len(f0))
    ])

    want = sum(max(1, n.syllables) for n in notes)
    segs = _syllables(f0, energy, want)
    if not segs:
        raise ValueError("no voiced frames found -- nothing to re-pitch")

    if auto_transpose:
        notes = transpose_to_voice(notes, float(np.median(f0[f0 > 0])))

    target = _melody_contour(
        len(f0), segs, notes, bpm, vibrato_hz, vibrato_cents,
        int(portamento_ms / FRAME_MS),
    )

    # Unvoiced frames stay unvoiced: forcing pitch onto a consonant is exactly
    # what makes naive re-pitching sound like a robot.
    new_f0 = np.where((f0 > 0) & (target > 0), target, 0.0)

    if sustain > 0:
        new_f0, sp, ap = _stretch_to_notes(new_f0, sp, ap, segs, notes, bpm, sustain)

    ap = _clean_aperiodicity(ap, new_f0, breathiness)
    new_f0 = _smooth_f0(new_f0)

    y = pyworld.synthesize(new_f0, sp, ap, sr, FRAME_MS)
    _write_wav(out_wav, y, sr)
    return len(y) / sr


def _clean_aperiodicity(ap: np.ndarray, f0: np.ndarray, breathiness: float) -> np.ndarray:
    """Suppress the noise component on voiced frames.

    Speech carries ~0.75 aperiodicity in the upper band. Sustained across a
    held note, that noise resynthesizes as a breathy ghost voice under the
    tone -- the single most obvious artifact of re-pitching speech. Unvoiced
    frames are left alone: consonants NEED their noise, and flattening them
    turns every 's' and 't' into a buzz.
    """
    out = ap.copy()
    voiced = f0 > 0
    if not voiced.any():
        return out
    # scale toward tonal, with a floor so it does not become a sterile buzz
    out[voiced] = np.clip(out[voiced] * breathiness, 0.001, 0.999)
    return np.ascontiguousarray(out)


def _smooth_f0(f0: np.ndarray, window: int = 5) -> np.ndarray:
    """Smooth pitch within voiced runs.

    Even with portamento at note starts, the stretched frames carry the
    original speech's micro-jitter, which reads as warbling rather than a held
    note. Smoothing is applied per voiced run so it never bleeds a pitch across
    an unvoiced consonant.
    """
    out = f0.copy()
    k = np.ones(window) / window
    for lo, hi in _voiced_runs(f0):
        if hi - lo < window * 2:
            continue
        seg = f0[lo:hi]
        pad = np.pad(seg, (window, window), mode="edge")
        out[lo:hi] = np.convolve(pad, k, mode="same")[window:-window]
    return out


def _stretch_to_notes(
    f0: np.ndarray,
    sp: np.ndarray,
    ap: np.ndarray,
    segs: list[tuple[int, int]],
    notes: list[Note],
    bpm: float,
    amount: float,
):
    """Stretch each voiced run toward its note's length by repeating frames.

    Speech gives every syllable roughly equal time; a melody does not. Without
    this the words land in the right pitch but the wrong rhythm, which reads as
    'speech with the pitch moved' rather than singing.
    """
    beat_frames = (60.0 / bpm) * 1000.0 / FRAME_MS

    want: dict[int, float] = {}
    idx = 0
    for note in notes:
        take = max(1, note.syllables)
        per = (note.beats * beat_frames) / take
        for s in range(idx, min(idx + take, len(segs))):
            want[s] = per
        idx += take

    f0_out, sp_out, ap_out = [], [], []
    cursor = 0
    for i, (lo, hi) in enumerate(segs):
        # unvoiced gap before this syllable passes through untouched
        f0_out.append(f0[cursor:lo]); sp_out.append(sp[cursor:lo]); ap_out.append(ap[cursor:lo])

        span = hi - lo
        target_len = want.get(i)
        if target_len:
            desired = span + (target_len - span) * amount
            n = max(4, int(round(desired)))
        else:
            n = span
        # Interpolate BETWEEN frames rather than repeating them. Repeating a
        # frame N times produces N identical glottal periods -- a periodic buzz
        # at the repeat rate, heard as a mechanical/robotic tone. Interpolating
        # keeps the vowel evolving across the held note, which is what a real
        # sustained vowel does.
        pos = np.linspace(0, span - 1, n)
        i0 = np.floor(pos).astype(int)
        i1 = np.minimum(i0 + 1, span - 1)
        w = (pos - i0)[:, None]
        f0_out.append(np.interp(pos, np.arange(span), f0[lo:hi]))
        sp_out.append(sp[lo:hi][i0] * (1 - w) + sp[lo:hi][i1] * w)
        ap_out.append(ap[lo:hi][i0] * (1 - w) + ap[lo:hi][i1] * w)
        cursor = hi

    f0_out.append(f0[cursor:]); sp_out.append(sp[cursor:]); ap_out.append(ap[cursor:])
    return (
        np.concatenate(f0_out),
        np.ascontiguousarray(np.concatenate(sp_out)),
        np.ascontiguousarray(np.concatenate(ap_out)),
    )
