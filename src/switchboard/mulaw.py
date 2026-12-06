"""Pure-Python ITU-T G.711 mu-law (PCMU) 8 kHz codec, vintage telephone audio
synthesizer, and Voice Activity Detection (VAD) for Twilio Media Streams.

Implemented without `audioop` so it runs identically on Python 3.10 through 3.14+.
"""

from __future__ import annotations

import base64
import math
from dataclasses import dataclass

SAMPLE_RATE_HZ = 8000
FRAME_SAMPLES_20MS = 160  # Twilio Media Streams standard 20ms PCMU frame
_MULAW_BIAS = 0x84
_MULAW_CLIP = 32635

# ITU-T Q.23 standard DTMF frequency pairs (row Hz, col Hz)
DTMF_FREQS: dict[str, tuple[float, float]] = {
    "1": (697.0, 1209.0),
    "2": (697.0, 1336.0),
    "3": (697.0, 1477.0),
    "4": (770.0, 1209.0),
    "5": (770.0, 1336.0),
    "6": (770.0, 1477.0),
    "7": (852.0, 1209.0),
    "8": (852.0, 1336.0),
    "9": (852.0, 1477.0),
    "*": (941.0, 1209.0),
    "0": (941.0, 1336.0),
    "#": (941.0, 1477.0),
}

_EXP_LUT = (
    0, 132, 396, 924, 1980, 4092, 8316, 16764,
)


def linear_to_mulaw_sample(sample: int) -> int:
    """Encode a signed 16-bit linear PCM sample (-32768..32767) into an 8-bit mu-law byte."""
    if sample < 0:
        sign = 0x80
        magnitude = -sample
    else:
        sign = 0x00
        magnitude = sample

    if magnitude > _MULAW_CLIP:
        magnitude = _MULAW_CLIP
    magnitude += _MULAW_BIAS

    exponent = 7
    exp_mask = 0x4000
    while exponent > 0 and (magnitude & exp_mask) == 0:
        exponent -= 1
        exp_mask >>= 1

    mantissa = (magnitude >> (exponent + 3)) & 0x0F
    return (~(sign | (exponent << 4) | mantissa)) & 0xFF


def mulaw_to_linear_sample(byte_val: int) -> int:
    """Decode an 8-bit ITU-T G.711 mu-law byte into a signed 16-bit PCM sample."""
    inv = (~byte_val) & 0xFF
    sign = inv & 0x80
    exponent = (inv >> 4) & 0x07
    mantissa = inv & 0x0F
    magnitude = _EXP_LUT[exponent] + (mantissa << (exponent + 3))
    return -magnitude if sign else magnitude


# Precomputed 256-entry decode lookup table for fast real-time frame analysis
_DECODE_TABLE: tuple[int, ...] = tuple(mulaw_to_linear_sample(b) for b in range(256))


def encode_pcm16_samples(samples: list[int]) -> bytes:
    """Encode a list of signed 16-bit PCM samples to raw mu-law bytes."""
    return bytes(linear_to_mulaw_sample(s) for s in samples)


def decode_mulaw_bytes(data: bytes) -> list[int]:
    """Decode raw mu-law bytes into signed 16-bit linear PCM samples."""
    tbl = _DECODE_TABLE
    return [tbl[b] for b in data]


def synthesize_dual_tone(
    freq_a: float,
    freq_b: float,
    duration_ms: int,
    amplitude: float = 0.28,
    fade_ms: int = 5,
    sample_rate: int = SAMPLE_RATE_HZ,
) -> bytes:
    """Synthesize a smooth-enveloped dual-frequency sine tone as 8 kHz mu-law bytes."""
    total = max(1, (sample_rate * duration_ms) // 1000)
    fade = min(total // 2, (sample_rate * fade_ms) // 1000)
    scale = max(0.0, min(1.0, amplitude)) * 16000.0
    two_pi_a = 2.0 * math.pi * freq_a / sample_rate
    two_pi_b = 2.0 * math.pi * freq_b / sample_rate

    samples: list[int] = []
    for i in range(total):
        env = 1.0
        if fade > 0:
            if i < fade:
                env = i / fade
            elif i >= total - fade:
                env = (total - 1 - i) / fade
        val = env * scale * (math.sin(two_pi_a * i) + math.sin(two_pi_b * i))
        samples.append(int(round(val)))
    return encode_pcm16_samples(samples)


def synthesize_ringback_440_480(duration_ms: int = 400) -> bytes:
    """Synthesize North American vintage ringback tone (440 Hz + 480 Hz)."""
    return synthesize_dual_tone(440.0, 480.0, duration_ms=duration_ms, amplitude=0.25)


def synthesize_dtmf_tone(digit: str, duration_ms: int = 120) -> bytes:
    """Synthesize a standard ITU-T Q.23 DTMF keypad tone as 8 kHz mu-law bytes."""
    pair = DTMF_FREQS.get(digit)
    if pair is None:
        raise ValueError(f"Unsupported DTMF digit: {digit!r}")
    return synthesize_dual_tone(pair[0], pair[1], duration_ms=duration_ms, amplitude=0.30)


def synthesize_rotary_click(pulses: int = 3) -> bytes:
    """Synthesize vintage mechanical switchboard cord-plug / rotary pulse clicks."""
    pulses = max(1, min(10, pulses))
    out = bytearray()
    silence_byte = linear_to_mulaw_sample(0)
    for _ in range(pulses):
        click = synthesize_dual_tone(1180.0, 1740.0, duration_ms=14, amplitude=0.24, fade_ms=2)
        out.extend(click)
        out.extend(bytes([silence_byte]) * ((SAMPLE_RATE_HZ * 46) // 1000))
    return bytes(out)


def synthesize_patch_chime() -> bytes:
    """Synthesize a warm two-note switchboard extension patch confirmation tone."""
    first = synthesize_dual_tone(523.25, 659.25, duration_ms=70, amplitude=0.22)
    second = synthesize_dual_tone(659.25, 783.99, duration_ms=90, amplitude=0.22)
    return first + second


def chunk_media_frames(mulaw_bytes: bytes, frame_size: int = FRAME_SAMPLES_20MS) -> list[str]:
    """Split raw mu-law bytes into base64-encoded 20ms Twilio Media Streams payloads."""
    if frame_size <= 0:
        raise ValueError("frame_size must be positive")
    if not mulaw_bytes:
        return []
    pad_byte = linear_to_mulaw_sample(0)
    frames: list[str] = []
    for offset in range(0, len(mulaw_bytes), frame_size):
        chunk = mulaw_bytes[offset : offset + frame_size]
        if len(chunk) < frame_size:
            chunk = chunk + bytes([pad_byte]) * (frame_size - len(chunk))
        frames.append(base64.b64encode(chunk).decode("ascii"))
    return frames


@dataclass(frozen=True)
class VadFrameStats:
    """Acoustic telemetry extracted from a single mu-law audio frame."""

    sample_count: int
    rms: float
    dbfs: float
    zero_crossing_rate: float
    is_speech: bool


def analyze_mulaw_frame(
    mulaw_bytes: bytes,
    dbfs_threshold: float = -34.0,
    min_zcr: float = 0.015,
    max_zcr: float = 0.65,
) -> VadFrameStats:
    """Compute RMS energy (dBFS), zero-crossing rate, and speech/silence classification."""
    if not mulaw_bytes:
        return VadFrameStats(0, 0.0, -96.0, 0.0, False)

    samples = decode_mulaw_bytes(mulaw_bytes)
    n = len(samples)
    sq_sum = 0.0
    crossings = 0
    prev = samples[0]
    for idx, s in enumerate(samples):
        sq_sum += float(s * s)
        if idx > 0 and ((prev < 0 <= s) or (prev >= 0 > s)):
            crossings += 1
        prev = s

    rms = math.sqrt(sq_sum / n)
    if rms <= 1e-6:
        dbfs = -96.0
    else:
        dbfs = max(-96.0, 20.0 * math.log10(rms / 32768.0))
    zcr = crossings / max(1, n - 1)
    is_speech = dbfs >= dbfs_threshold and (min_zcr <= zcr <= max_zcr)
    return VadFrameStats(
        sample_count=n,
        rms=round(rms, 2),
        dbfs=round(dbfs, 2),
        zero_crossing_rate=round(zcr, 4),
        is_speech=is_speech,
    )
