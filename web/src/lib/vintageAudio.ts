// Web Audio API vintage 1947 telephone tone synthesizer + optional Web Speech TTS/Mic
// Uses exact ITU-T Q.23 DTMF frequencies & 440+480 Hz North American ringback
// matching src/switchboard/mulaw.py.

export const DTMF_FREQS: Record<string, [number, number]> = {
  '1': [697, 1209],
  '2': [697, 1336],
  '3': [697, 1477],
  '4': [770, 1209],
  '5': [770, 1336],
  '6': [770, 1477],
  '7': [852, 1209],
  '8': [852, 1336],
  '9': [852, 1477],
  '*': [941, 1209],
  '0': [941, 1336],
  '#': [941, 1477],
};

let sharedCtx: AudioContext | null = null;

function getCtx(): AudioContext | null {
  if (typeof window === 'undefined') return null;
  const Ctor = window.AudioContext || (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
  if (!Ctor) return null;
  if (!sharedCtx) sharedCtx = new Ctor();
  if (sharedCtx.state === 'suspended') {
    void sharedCtx.resume().catch(() => {});
  }
  return sharedCtx;
}

function playDualTone(f1: number, f2: number, durationSec: number, gainPeak = 0.08, delaySec = 0): void {
  const ctx = getCtx();
  if (!ctx) return;
  const now = ctx.currentTime + delaySec;
  const o1 = ctx.createOscillator();
  const o2 = ctx.createOscillator();
  const g = ctx.createGain();
  o1.type = 'sine';
  o2.type = 'sine';
  o1.frequency.setValueAtTime(f1, now);
  o2.frequency.setValueAtTime(f2, now);

  g.gain.setValueAtTime(0.0001, now);
  g.gain.linearRampToValueAtTime(gainPeak, now + 0.008);
  g.gain.setValueAtTime(gainPeak, now + Math.max(0.01, durationSec - 0.015));
  g.gain.exponentialRampToValueAtTime(0.0001, now + durationSec);

  o1.connect(g);
  o2.connect(g);
  g.connect(ctx.destination);
  o1.start(now);
  o2.start(now);
  o1.stop(now + durationSec + 0.01);
  o2.stop(now + durationSec + 0.01);
}

export function playDtmfTone(digit: string): void {
  const pair = DTMF_FREQS[digit];
  if (!pair) return;
  playDualTone(pair[0], pair[1], 0.11, 0.07);
}

export function playPatchEffect(kind: 'ringback' | 'patch' | 'knock' | 'siren' | null): void {
  if (!kind) return;
  if (kind === 'ringback') {
    playDualTone(440, 480, 0.28, 0.06, 0);
    playDualTone(440, 480, 0.28, 0.06, 0.36);
  } else if (kind === 'patch') {
    playDualTone(523.25, 659.25, 0.075, 0.06, 0);
    playDualTone(659.25, 783.99, 0.11, 0.06, 0.08);
  } else if (kind === 'knock') {
    playDualTone(1180, 1740, 0.025, 0.09, 0);
    playDualTone(1180, 1740, 0.025, 0.09, 0.09);
  } else if (kind === 'siren') {
    playDualTone(587.33, 880, 0.2, 0.06, 0);
    playDualTone(659.25, 987.77, 0.26, 0.06, 0.21);
  }
}

export function speakNoirLine(text: string, ext: string, enabled: boolean): void {
  if (!enabled || typeof window === 'undefined' || !('speechSynthesis' in window)) return;
  window.speechSynthesis.cancel();
  const utt = new SpeechSynthesisUtterance(text);
  utt.lang = 'en-US';
  if (ext === '0') {
    utt.pitch = 0.96;
    utt.rate = 1.04;
  } else if (ext === '4') {
    utt.pitch = 1.06;
    utt.rate = 1.12; // nervous pianist cadence
  } else if (ext === '6') {
    utt.pitch = 0.88;
    utt.rate = 0.94; // icy estate counsel
  } else if (ext === '8') {
    utt.pitch = 1.08;
    utt.rate = 0.98; // anxious bellman
  } else {
    utt.pitch = 0.8;
    utt.rate = 0.96; // Captain Holloway
  }
  window.speechSynthesis.speak(utt);
}

export function stopSpeech(): void {
  if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
    window.speechSynthesis.cancel();
  }
}

/** Deterministic G.711 mu-law quantization preview metrics for the Media Streams telemetry tab. */
export function computeSampleMulawStats(mode: 'silence' | 'ringback' | 'speech' | 'dtmf'): {
  dbfs: number;
  zcr: number;
  isSpeech: boolean;
  frameBytes: number;
  waveform: number[];
} {
  const n = 48;
  const waveform: number[] = [];
  if (mode === 'silence') {
    for (let i = 0; i < n; i++) waveform.push(0);
    return { dbfs: -96.0, zcr: 0.0, isSpeech: false, frameBytes: 160, waveform };
  }
  const f1 = mode === 'ringback' ? 440 : mode === 'dtmf' ? 770 : 320;
  const f2 = mode === 'ringback' ? 480 : mode === 'dtmf' ? 1209 : 610;
  const amp = mode === 'speech' ? 0.72 : 0.42;
  let sq = 0;
  let crossings = 0;
  let prev = 0;
  for (let i = 0; i < n; i++) {
    const t = i / 8000;
    const v = amp * 0.5 * (Math.sin(2 * Math.PI * f1 * t * 3) + Math.sin(2 * Math.PI * f2 * t * 3));
    waveform.push(Number(v.toFixed(3)));
    sq += v * v;
    if (i > 0 && ((prev < 0 && v >= 0) || (prev >= 0 && v < 0))) crossings += 1;
    prev = v;
  }
  const rms = Math.sqrt(sq / n);
  const dbfs = Number(Math.max(-96, 20 * Math.log10(Math.max(1e-5, rms))).toFixed(2));
  const zcr = Number((crossings / (n - 1)).toFixed(4));
  return { dbfs, zcr, isSpeech: dbfs >= -34, frameBytes: 160, waveform };
}
