import { useEffect, useMemo, useRef, useState } from 'react';
import {
  Activity,
  Award,
  Mic,
  Network,
  Phone,
  PhoneCall,
  PhoneForwarded,
  PhoneOff,
  RotateCcw,
  Send,
  ShieldAlert,
  Volume2,
  VolumeX,
  Zap,
} from 'lucide-react';
import {
  buildTwimlPreview,
  CASES,
  createSession,
  dialDtmf,
  getCaseById,
  HOLLOWAY_VOICE,
  sendPrompt,
  triggerBargeIn,
  type SessionState,
  type TurnOutcome,
} from './lib/noirEngine';
import {
  computeSampleMulawStats,
  playDtmfTone,
  playPatchEffect,
  speakNoirLine,
  stopSpeech,
} from './lib/vintageAudio';

type ViewTab = 'switchboard' | 'corkboard' | 'wire';
type AudioSample = 'silence' | 'ringback' | 'speech' | 'dtmf';

const STORAGE_PREFIX = 'switchboard1947_v1_';

function loadSaved(caseId: string): Partial<SessionState> | undefined {
  try {
    const raw = localStorage.getItem(STORAGE_PREFIX + caseId);
    return raw ? (JSON.parse(raw) as Partial<SessionState>) : undefined;
  } catch {
    return undefined;
  }
}

function saveProgress(s: SessionState): void {
  try {
    localStorage.setItem(
      STORAGE_PREFIX + s.caseId,
      JSON.stringify({
        callCount: s.callCount,
        discoveredClues: s.discoveredClues,
        contradictions: s.contradictions,
        bargeInCount: s.bargeInCount,
        accusationAttempts: s.accusationAttempts,
        solved: s.solved,
        rank: s.rank,
        charStates: s.charStates,
      }),
    );
  } catch {
    // ignore quota/private-mode storage errors
  }
}

const KEYPAD: { d: string; sub: string }[] = [
  { d: '1', sub: ' ' },
  { d: '2', sub: 'ABC' },
  { d: '3', sub: 'DEF' },
  { d: '4', sub: 'VICTOR' },
  { d: '5', sub: 'JKL' },
  { d: '6', sub: 'CLARA' },
  { d: '7', sub: 'PQRS' },
  { d: '8', sub: 'ARTHUR' },
  { d: '9', sub: 'ACCUSE' },
  { d: '*', sub: 'KNOCK' },
  { d: '0', sub: 'MABEL' },
  { d: '#', sub: 'RECAP' },
];

export function App() {
  const [tab, setTab] = useState<ViewTab>('switchboard');
  const [caseId, setCaseId] = useState<string>('case-408');
  const [session, setSession] = useState<SessionState>(() => createSession('case-408').state);
  const [input, setInput] = useState('');
  const [tonesOn, setTonesOn] = useState(true);
  const [ttsOn, setTtsOn] = useState(false);
  const [banner, setBanner] = useState<string | null>(null);

  // Live streaming typewriter simulation so user can test BARGE-IN mid-sentence!
  const [streamingText, setStreamingText] = useState<string | null>(null);
  const [streamFull, setStreamFull] = useState<string>('');
  const [streamStartMs, setStreamStartMs] = useState<number>(0);
  const streamTimer = useRef<number | null>(null);
  const feedRef = useRef<HTMLDivElement | null>(null);

  // Twilio Wire & Outbound Call tab state
  const [twimlMode, setTwimlMode] = useState<'relay' | 'stream'>('relay');
  const [backendUrl, setBackendUrl] = useState('https://switchboard-1947.onrender.com');
  const [judgePhone, setJudgePhone] = useState('+14155550199');
  const [outboundReceipt, setOutboundReceipt] = useState<string | null>(null);
  const [audioSample, setAudioSample] = useState<AudioSample>('speech');

  const activeCase = useMemo(() => getCaseById(caseId), [caseId]);
  const activeChar = activeCase.characters[session.activeExt];
  const activeCharState = session.charStates[session.activeExt];
  const mulawStats = useMemo(() => computeSampleMulawStats(audioSample), [audioSample]);

  const stopStream = () => {
    if (streamTimer.current !== null) {
      window.clearInterval(streamTimer.current);
      streamTimer.current = null;
    }
    setStreamingText(null);
    setStreamFull('');
  };

  useEffect(() => {
    return () => {
      stopStream();
      stopSpeech();
    };
  }, []);

  useEffect(() => {
    if (feedRef.current) {
      feedRef.current.scrollTop = feedRef.current.scrollHeight;
    }
  }, [session.transcript.length, streamingText]);

  const applyOutcome = (out: TurnOutcome) => {
    stopStream();
    setSession(out.state);
    saveProgress(out.state);

    if (tonesOn && out.patchTone) playPatchEffect(out.patchTone);
    speakNoirLine(out.text, out.speakerExt, ttsOn);

    if (out.unlockedClues.length > 0) {
      const names = out.unlockedClues.map((id) => activeCase.clues[id]?.title ?? id).join(', ');
      setBanner(
        out.eventKind === 'barge_in_slip'
          ? `BARGE-IN SLIP! Rattled ${out.speakerName} dropped clue: ${names}`
          : out.eventKind === 'contradiction_caught'
            ? `CONTRADICTION CAUGHT! Alibi cracked -> ${names}`
            : `Clue pinned to corkboard: ${names}`,
      );
    } else if (out.verdict?.solved) {
      setBanner(`CASE CLOSED — RANK ${out.verdict.rank}! Warrant issued for ${out.verdict.culprit}.`);
    }

    // Stream tokens progressively so caller can click BARGE-IN mid-sentence
    const words = out.text.split(' ');
    if (words.length > 4) {
      let idx = 2;
      setStreamFull(out.text);
      setStreamingText(words.slice(0, idx).join(' '));
      setStreamStartMs(Date.now());
      streamTimer.current = window.setInterval(() => {
        idx += 2;
        if (idx >= words.length) {
          stopStream();
        } else {
          setStreamingText(words.slice(0, idx).join(' '));
        }
      }, 155);
    }
  };

  const handleDial = (digit: string) => {
    if (tonesOn) playDtmfTone(digit);
    applyOutcome(dialDtmf(session, digit));
  };

  const handleSend = (textOverride?: string) => {
    const q = (textOverride ?? input).trim();
    if (!q) return;
    setInput('');
    applyOutcome(sendPrompt(session, q));
  };

  const handleBargeIn = () => {
    stopSpeech();
    const lastNpc = [...session.transcript].reverse().find((t) => t.role === 'npc');
    const prefix =
      streamingText ||
      (lastNpc ? lastNpc.text.split(' ').slice(0, 7).join(' ') : 'I stayed right here');
    const dur = streamingText ? Math.max(120, Date.now() - streamStartMs) : 390;
    stopStream();
    applyOutcome(triggerBargeIn(session, prefix, dur));
  };

  const handleSwitchCase = (nextCase: string) => {
    stopStream();
    stopSpeech();
    setCaseId(nextCase);
    const saved = loadSaved(nextCase);
    const out = createSession(nextCase, saved);
    setSession(out.state);
    saveProgress(out.state);
    setBanner(
      out.state.returningCaller
        ? `Returning call #${out.state.callCount} — Mabel restored ${out.state.discoveredClues.length} pinned clues.`
        : `Switched line to ${getCaseById(nextCase).title}.`,
    );
  };

  const handleHangUpAndCallBack = () => {
    stopStream();
    stopSpeech();
    saveProgress(session);
    const out = createSession(caseId, loadSaved(caseId));
    setSession(out.state);
    saveProgress(out.state);
    if (tonesOn) playPatchEffect('ringback');
    setBanner(`Hung up & redialed! Call #${out.state.callCount} — Mabel remembers your ${out.state.discoveredClues.length} clues.`);
  };

  const handleFreshReset = () => {
    stopStream();
    stopSpeech();
    try {
      localStorage.removeItem(STORAGE_PREFIX + caseId);
    } catch {
      // ignore
    }
    const out = createSession(caseId);
    setSession(out.state);
    setBanner('Dossier wiped clean. Fresh call connected to Extension 0.');
  };

  const handleMic = () => {
    const w = window as unknown as {
      SpeechRecognition?: new () => { lang: string; onresult: (e: { results: { 0: { 0: { transcript: string } } } }) => void; start: () => void };
      webkitSpeechRecognition?: new () => { lang: string; onresult: (e: { results: { 0: { 0: { transcript: string } } } }) => void; start: () => void };
    };
    const Rec = w.SpeechRecognition || w.webkitSpeechRecognition;
    if (!Rec) {
      setBanner('Browser Web Speech mic unavailable here — type a line or click a quick-prompt chip below.');
      return;
    }
    const r = new Rec();
    r.lang = 'en-US';
    r.onresult = (ev) => {
      const spoken = ev.results[0][0].transcript;
      if (spoken) handleSend(spoken);
    };
    r.start();
    setBanner('Listening via browser microphone… speak your question now.');
  };

  const handleOutboundTrigger = async () => {
    const cleanPhone = judgePhone.trim();
    if (!/^\+\d{7,15}$/.test(cleanPhone)) {
      setOutboundReceipt('Error: Phone must be valid E.164 format (e.g. +14155550199).');
      return;
    }
    try {
      const target = `${backendUrl.replace(/\/+$/, '')}/api/call/outbound`;
      const res = await fetch(target, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ to: cleanPhone, case_id: caseId, mode: twimlMode }),
      });
      const json = await res.json();
      setOutboundReceipt(JSON.stringify(json, null, 2));
    } catch {
      setOutboundReceipt(
        JSON.stringify(
          {
            mode: 'sandbox-preview',
            status: 'ready_for_backend',
            to: cleanPhone,
            case_id: caseId,
            transport: twimlMode === 'relay' ? 'ConversationRelay' : 'Media Streams (PCMU 8kHz)',
            hint: 'Run `python -m switchboard.server` locally or deploy via render.yaml with TWILIO_* env vars to place a live PSTN call.',
          },
          null,
          2,
        ),
      );
    }
  };

  const totalClues = Object.keys(activeCase.clues).length;
  const activeVoice = activeChar ? activeChar.voiceId : HOLLOWAY_VOICE;

  return (
    <div className="shell">
      <header className="header">
        <div className="brand">
          <div className="brand-seal" aria-hidden="true">
            <Phone size={22} />
          </div>
          <div>
            <h1>SWITCHBOARD 1947</h1>
            <p>Exchange {activeCase.exchange} · Interactive Film-Noir Voice-First NPC Mystery for Twilio</p>
          </div>
        </div>

        <div className="header-controls">
          <span className="pill pill-live">
            <span className="dot" />
            LINE LIVE · CALL #{session.callCount}
          </span>
          <span className="pill pill-brass">
            CLUES {session.discoveredClues.length}/{totalClues} · BARGE-INS {session.bargeInCount}
          </span>
          {session.solved && session.rank && (
            <span className="pill pill-solved">
              <Award size={13} />
              SOLVED · RANK {session.rank}
            </span>
          )}
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => setTonesOn((v) => !v)}
            title="Toggle ITU-T Q.23 DTMF & vintage ringback tones"
          >
            {tonesOn ? <Volume2 size={13} /> : <VolumeX size={13} />}
            Tones {tonesOn ? 'ON' : 'OFF'}
          </button>
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => {
              const next = !ttsOn;
              setTtsOn(next);
              if (!next) stopSpeech();
            }}
          >
            TTS {ttsOn ? 'ON' : 'OFF'}
          </button>
        </div>
      </header>

      <div className="tabs-row">
        <nav className="tabs" aria-label="Switchboard Views">
          <button
            type="button"
            className={`tab-btn ${tab === 'switchboard' ? 'active' : ''}`}
            onClick={() => setTab('switchboard')}
          >
            <PhoneCall size={15} />
            Live Switchboard
          </button>
          <button
            type="button"
            className={`tab-btn ${tab === 'corkboard' ? 'active' : ''}`}
            onClick={() => setTab('corkboard')}
          >
            <Network size={15} />
            Red-String Corkboard ({session.contradictions.length})
          </button>
          <button
            type="button"
            className={`tab-btn ${tab === 'wire' ? 'active' : ''}`}
            onClick={() => setTab('wire')}
          >
            <Activity size={15} />
            Twilio Wire &amp; μ-Law Audio
          </button>
        </nav>

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'center' }}>
          <select
            className="select"
            aria-label="Select Mystery Case"
            value={caseId}
            onChange={(e) => handleSwitchCase(e.target.value)}
          >
            {CASES.map((c) => (
              <option key={c.id} value={c.id}>
                Case: {c.title}
              </option>
            ))}
          </select>
          <button type="button" className="btn btn-sm" onClick={handleHangUpAndCallBack}>
            <PhoneOff size={12} />
            Hang Up &amp; Call Back
          </button>
          <button type="button" className="btn btn-sm" onClick={handleFreshReset}>
            <RotateCcw size={12} />
            Reset Case
          </button>
        </div>
      </div>

      {banner && (
        <div className="banner-toast" role="status">
          <span>{banner}</span>
          <button type="button" className="btn btn-sm" onClick={() => setBanner(null)}>
            Dismiss
          </button>
        </div>
      )}

      {tab === 'switchboard' && (
        <div className="board-grid">
          {/* Left: Patch Panel & Rotary DTMF Keypad */}
          <aside>
            <div className="panel">
              <h2 className="panel-title">
                <span>Cord-Board Extensions</span>
                <span style={{ fontFamily: 'var(--mono)', fontSize: '0.7rem', color: 'var(--text-dim)' }}>
                  DTMF
                </span>
              </h2>
              {(['0', '4', '6', '8'] as const).map((ext) => {
                const ch = activeCase.characters[ext];
                const st = session.charStates[ext];
                return (
                  <button
                    key={ext}
                    type="button"
                    className={`ext-card ${session.activeExt === ext ? 'active' : ''}`}
                    onClick={() => handleDial(ext)}
                  >
                    <div className="ext-head">
                      <span>{ch.name}</span>
                      <span className="ext-badge">EXT {ext}</span>
                    </div>
                    <div className="ext-sub">
                      <span>{ch.room}</span>
                      <span className={`style-tag style-${ch.bargeInStyle}`}>
                        {ch.bargeInStyle}
                      </span>
                    </div>
                    <div className="ext-sub" style={{ fontFamily: 'var(--mono)', fontSize: '0.68rem' }}>
                      <span>CMP {st.composure} · TRT {st.trust}</span>
                      <span style={{ color: st.alibiStatus === 'cracked' ? '#fb7185' : st.alibiStatus === 'shaken' ? '#f0c975' : '#86efac' }}>
                        {st.alibiStatus.toUpperCase()}
                      </span>
                    </div>
                  </button>
                );
              })}

              <button
                type="button"
                className={`ext-card ${session.activeExt === '9' ? 'active' : ''}`}
                onClick={() => handleDial('9')}
              >
                <div className="ext-head">
                  <span>Captain Holloway</span>
                  <span className="ext-badge" style={{ color: '#fda4af' }}>EXT 9</span>
                </div>
                <div className="ext-sub">
                  <span>Homicide Desk</span>
                  <span style={{ color: '#fda4af', fontFamily: 'var(--mono)', fontSize: '0.68rem' }}>
                    ACCUSE
                  </span>
                </div>
              </button>
            </div>

            <div className="panel">
              <h2 className="panel-title">
                <span>DTMF Keypad</span>
                <span style={{ fontFamily: 'var(--mono)', fontSize: '0.7rem', color: 'var(--brass)' }}>
                  {session.dtmfBuffer ? `BUF: ${session.dtmfBuffer}_` : 'ITU-T Q.23'}
                </span>
              </h2>
              <div className="keypad">
                {KEYPAD.map((k) => (
                  <button
                    key={k.d}
                    type="button"
                    className="key-btn"
                    onClick={() => handleDial(k.d)}
                  >
                    {k.d}
                    <span>{k.sub}</span>
                  </button>
                ))}
              </div>
              <p style={{ margin: '10px 0 0', fontSize: '0.72rem', color: 'var(--text-dim)' }}>
                Tip: Dial <strong>*9</strong> on Ext. 8 for Mabel&apos;s secret night-shift knock, or{' '}
                <strong>#</strong> anywhere for a dossier recap.
              </p>
            </div>
          </aside>

          {/* Center: Live Call Handset, Streaming Transcript & Barge-In */}
          <main>
            <div className="panel">
              <div className="call-banner">
                <div>
                  <div style={{ fontFamily: 'var(--serif)', fontWeight: 700, fontSize: '1.05rem', color: 'var(--brass-bright)' }}>
                    {activeChar ? `${activeChar.name} — ${activeChar.role}` : 'Captain Holloway — Homicide Desk'}
                  </div>
                  <div style={{ fontFamily: 'var(--mono)', fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                    EXT {session.activeExt} · {activeChar ? activeChar.room : 'Precinct Direct'} · TTS {activeVoice}
                  </div>
                </div>

                <button
                  type="button"
                  className="btn btn-barge"
                  onClick={handleBargeIn}
                  title="Send Twilio ConversationRelay `interrupt` + Media Streams `clear` mid-sentence!"
                >
                  <Zap size={15} />
                  {streamingText ? 'BARGE-IN NOW!' : 'BARGE-IN (INTERRUPT)'}
                </button>
              </div>

              <div className="transcript" ref={feedRef}>
                {session.transcript.map((line, i) => {
                  const isLatestNpc =
                    i === session.transcript.length - 1 && line.role === 'npc' && streamingText !== null;
                  const extraCls =
                    line.kind === 'contradiction'
                      ? 'contradiction'
                      : line.kind === 'barge_in_slip' || line.kind === 'secret_knock'
                        ? 'slip'
                        : line.kind === 'case_solved'
                          ? 'solved'
                          : '';
                  return (
                    <div key={line.id} className={`msg msg-${line.role} ${extraCls}`}>
                      <div className="msg-meta">
                        <span>
                          {line.speaker} {line.role === 'npc' ? `(EXT ${line.ext})` : ''}
                        </span>
                        {line.interrupted && (
                          <span style={{ color: '#fda4af' }}>
                            [INTERRUPTED @ {line.durationMs}ms]
                          </span>
                        )}
                      </div>
                      <div>{isLatestNpc ? `${streamingText} ▍` : line.text}</div>
                    </div>
                  );
                })}
              </div>

              <div className="prompt-chips">
                {activeChar
                  ? activeChar.suggestedPrompts.map((p) => (
                      <button
                        key={p}
                        type="button"
                        className="chip"
                        onClick={() => handleSend(p.replace(/\s*\(then.*\)$/i, ''))}
                      >
                        {p}
                      </button>
                    ))
                  : [
                      `Arrest ${activeCase.culpritName} over ${activeCase.motiveKeywords[0]}!`,
                      'Arrest Victor Crane for stealing it!',
                      'Arrest Clara Sterling for the money!',
                    ].map((p) => (
                      <button key={p} type="button" className="chip" onClick={() => handleSend(p)}>
                        {p}
                      </button>
                    ))}
              </div>

              <form
                className="compose-row"
                onSubmit={(e) => {
                  e.preventDefault();
                  handleSend();
                }}
              >
                <input
                  className="input"
                  style={{ flex: 1 }}
                  placeholder={
                    session.activeExt === '9'
                      ? 'Name the culprit & motive (e.g. Arrest Clara Sterling for the inheritance codicil)…'
                      : `Speak to ${activeChar?.name ?? 'operator'} (or say "connect clara")…`
                  }
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                />
                <button type="button" className="btn" onClick={handleMic} title="Speak via browser mic">
                  <Mic size={15} />
                </button>
                <button type="submit" className="btn btn-brass">
                  <Send size={14} />
                  Speak
                </button>
              </form>
              {streamFull && (
                <div style={{ marginTop: 6, fontSize: '0.72rem', fontFamily: 'var(--mono)', color: '#fda4af' }}>
                  ● NPC streaming tokens… click BARGE-IN NOW to cut across their line!
                </div>
              )}
            </div>
          </main>

          {/* Right: Live NPC Psychology Gauges & Evidence Dossier */}
          <aside>
            <div className="panel">
              <h2 className="panel-title">
                <span>Live Psychology</span>
                <ShieldAlert size={15} />
              </h2>
              {activeChar && activeCharState ? (
                <>
                  <div style={{ fontSize: '0.76rem', color: 'var(--text-muted)', marginBottom: 10 }}>
                    Barge-in archetype:{' '}
                    <span className={`style-tag style-${activeChar.bargeInStyle}`}>
                      {activeChar.bargeInStyle}
                    </span>{' '}
                    —{' '}
                    {activeChar.bargeInStyle === 'rattles'
                      ? 'Interrupting drops composure fast; slips secret clue at ≤ 35!'
                      : activeChar.bargeInStyle === 'hardens'
                        ? 'Interrupting angers counsel (−14 trust). Confront with hard proof instead!'
                        : activeChar.bargeInStyle === 'flustered'
                          ? 'Build trust ≥ 60 gently or dial *9.'
                          : 'Calm under pressure.'}
                  </div>
                  {[
                    { label: 'Trust', val: activeCharState.trust, color: '#22c55e' },
                    { label: 'Composure', val: activeCharState.composure, color: '#d4a44a' },
                    { label: 'Suspicion', val: activeCharState.suspicion, color: '#f43f5e' },
                  ].map((g) => (
                    <div key={g.label} className="gauge-row">
                      <div className="gauge-label">
                        <span>{g.label}</span>
                        <span>{g.val}/100</span>
                      </div>
                      <div className="gauge-track">
                        <div className="gauge-fill" style={{ width: `${g.val}%`, background: g.color }} />
                      </div>
                    </div>
                  ))}
                  <div style={{ fontFamily: 'var(--mono)', fontSize: '0.71rem', color: 'var(--text-dim)', marginTop: 8 }}>
                    Alibi: <strong>{activeCharState.alibiStatus.toUpperCase()}</strong> · Interrupted:{' '}
                    {activeCharState.timesInterrupted}×
                  </div>
                </>
              ) : (
                <p style={{ margin: 0, fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                  Captain Holloway demands at least <strong>2 key clues</strong> before signing an
                  arrest warrant. Include <strong>motive + 3 key clues + 1 contradiction</strong>{' '}
                  for <strong>Rank S</strong>!
                </p>
              )}
            </div>

            <div className="panel">
              <h2 className="panel-title">
                <span>Evidence Dossier</span>
                <span style={{ fontFamily: 'var(--mono)', fontSize: '0.72rem' }}>
                  {session.discoveredClues.length}/{totalClues}
                </span>
              </h2>
              <p style={{ margin: '0 0 10px', fontSize: '0.74rem', color: 'var(--text-dim)' }}>
                {activeCase.briefing}
              </p>
              {session.discoveredClues.length === 0 ? (
                <p style={{ fontSize: '0.78rem', color: 'var(--text-muted)', fontStyle: 'italic' }}>
                  No evidence pinned yet. Start by asking Mabel about the call log!
                </p>
              ) : (
                session.discoveredClues.map((cid) => {
                  const cl = activeCase.clues[cid];
                  if (!cl) return null;
                  const cls =
                    cl.unlockMethod === 'barge_in'
                      ? 'barge'
                      : cl.unlockMethod === 'contradiction'
                        ? 'contra'
                        : cl.unlockMethod === 'secret_knock'
                          ? 'knock'
                          : '';
                  return (
                    <div key={cid} className={`clue-slip ${cls}`}>
                      <div className="clue-title">
                        <span>{cl.title}</span>
                        <span style={{ fontFamily: 'var(--mono)', fontSize: '0.66rem', color: 'var(--brass)' }}>
                          EXT {cl.sourceExt}
                        </span>
                      </div>
                      <div className="clue-summary">{cl.summary}</div>
                    </div>
                  );
                })
              )}
            </div>
          </aside>
        </div>
      )}

      {tab === 'corkboard' && (
        <section className="panel">
          <h2 className="panel-title">
            <span>Dynamic Red-String Evidence Corkboard — {activeCase.title}</span>
            <span style={{ fontFamily: 'var(--mono)', fontSize: '0.74rem', color: '#fda4af' }}>
              {session.contradictions.length} contradictions proven · {session.discoveredClues.length}/{totalClues} clues pinned
            </span>
          </h2>
          <div style={{ overflowX: 'auto' }}>
            <svg
              viewBox="0 0 960 440"
              style={{
                width: '100%',
                minWidth: 680,
                background: 'radial-gradient(circle, #2a2016 0%, #17110b 100%)',
                borderRadius: 12,
                border: '1px solid #4d3b26',
              }}
              role="img"
              aria-label="Red-string detective evidence graph"
            >
              {/* Suspect nodes row */}
              {(['0', '4', '6', '8'] as const).map((ext, idx) => {
                const x = 130 + idx * 230;
                const y = 90;
                const ch = activeCase.characters[ext];
                const st = session.charStates[ext];
                const border =
                  st.alibiStatus === 'cracked'
                    ? '#fb7185'
                    : st.alibiStatus === 'shaken'
                      ? '#f0c975'
                      : '#d4a44a';
                return (
                  <g key={ext}>
                    <rect
                      x={x - 95}
                      y={y - 44}
                      width={190}
                      height={88}
                      rx={10}
                      fill="#1d160f"
                      stroke={border}
                      strokeWidth={st.alibiStatus === 'cracked' ? 3 : 1.6}
                    />
                    <circle cx={x} cy={y - 44} r={6} fill="#e11d48" />
                    <text x={x} y={y - 16} textAnchor="middle" fill="#f0c975" fontSize={13} fontWeight={700} fontFamily="Georgia, serif">
                      {ch.name}
                    </text>
                    <text x={x} y={y + 4} textAnchor="middle" fill="#b0a38e" fontSize={10.5} fontFamily="monospace">
                      EXT {ext} · {ch.room}
                    </text>
                    <text x={x} y={y + 24} textAnchor="middle" fill={border} fontSize={10} fontFamily="monospace">
                      ALIBI: {st.alibiStatus.toUpperCase()} · CMP {st.composure}
                    </text>
                  </g>
                );
              })}

              {/* Clue pins & source strings */}
              {Object.values(activeCase.clues).map((clue, idx, arr) => {
                const unlocked = session.discoveredClues.includes(clue.id);
                const x = 90 + (idx * 780) / Math.max(1, arr.length - 1);
                const y = idx % 2 === 0 ? 275 : 355;
                const srcIdx = ['0', '4', '6', '8'].indexOf(clue.sourceExt);
                const sx = 130 + srcIdx * 230;
                const sy = 134;
                const contraIdx = clue.contradictsExt ? ['0', '4', '6', '8'].indexOf(clue.contradictsExt) : -1;
                const cx = 130 + contraIdx * 230;
                return (
                  <g key={clue.id} opacity={unlocked ? 1 : 0.25}>
                    <line x1={sx} y1={sy} x2={x} y2={y - 26} stroke="#d4a44a" strokeWidth={unlocked ? 1.8 : 1} strokeDasharray={unlocked ? undefined : '4 4'} />
                    {contraIdx >= 0 && unlocked && (
                      <line x1={x} y1={y - 26} x2={cx} y2={sy} stroke="#e11d48" strokeWidth={2.4} strokeDasharray="6 4" />
                    )}
                    <rect
                      x={x - 74}
                      y={y - 26}
                      width={148}
                      height={54}
                      rx={6}
                      fill={unlocked ? '#f3ead8' : '#261f17'}
                      stroke={clue.unlockMethod === 'contradiction' ? '#e11d48' : '#8a6c38'}
                      strokeWidth={1.6}
                    />
                    <circle cx={x} cy={y - 26} r={4.5} fill={unlocked ? '#e11d48' : '#6b5e4e'} />
                    <text x={x} y={y - 5} textAnchor="middle" fill={unlocked ? '#1a120a' : '#8d8170'} fontSize={9.2} fontWeight={700} fontFamily="monospace">
                      {unlocked ? clue.title.slice(0, 22) : '??? LOCKED CLUE'}
                    </text>
                    <text x={x} y={y + 13} textAnchor="middle" fill={unlocked ? '#594225' : '#6b5e4e'} fontSize={8.5} fontFamily="monospace">
                      {clue.unlockMethod.replace('_', '-').toUpperCase()}
                    </text>
                  </g>
                );
              })}
            </svg>
          </div>
          <p style={{ marginTop: 10, fontSize: '0.78rem', color: 'var(--text-muted)' }}>
            Gold strings link clues to the room extension where they were uncovered; dashed crimson
            strings mark clues that <strong>contradict another suspect&apos;s alibi</strong>.
          </p>
        </section>
      )}

      {tab === 'wire' && (
        <div className="two-col">
          <section className="panel">
            <h2 className="panel-title">
              <span>Live Twilio Wire Frames ({session.wireLog.length})</span>
              <span style={{ fontFamily: 'var(--mono)', fontSize: '0.7rem' }}>JSON-WS</span>
            </h2>
            <div style={{ maxHeight: 340, overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: 6 }}>
              {session.wireLog.map((f) => (
                <pre key={f.id} className="code-box" style={{ padding: '7px 10px', fontSize: '0.71rem' }}>
                  {`${f.dir === 'in' ? '← TWILIO' : '→ SERVER'} [${f.transport.toUpperCase()}] ${JSON.stringify(f.payload)}`}
                </pre>
              ))}
            </div>

            <h2 className="panel-title" style={{ marginTop: 18 }}>
              <span>Media Streams G.711 μ-Law VAD Inspector (8 kHz)</span>
            </h2>
            <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 10 }}>
              {(['silence', 'ringback', 'dtmf', 'speech'] as AudioSample[]).map((m) => (
                <button
                  key={m}
                  type="button"
                  className={`btn btn-sm ${audioSample === m ? 'btn-brass' : ''}`}
                  onClick={() => setAudioSample(m)}
                >
                  {m.toUpperCase()}
                </button>
              ))}
            </div>
            <svg viewBox="0 0 480 90" style={{ width: '100%', background: '#090705', borderRadius: 8, border: '1px solid var(--border)' }}>
              <line x1={0} y1={45} x2={480} y2={45} stroke="#2a2117" strokeWidth={1} />
              <polyline
                fill="none"
                stroke={mulawStats.isSpeech ? '#22c55e' : '#d4a44a'}
                strokeWidth={2}
                points={mulawStats.waveform
                  .map((v, i) => `${(i * 480) / (mulawStats.waveform.length - 1)},${45 - v * 36}`)
                  .join(' ')}
              />
            </svg>
            <div style={{ fontFamily: 'var(--mono)', fontSize: '0.74rem', color: 'var(--text-muted)', marginTop: 6 }}>
              Frame: {mulawStats.frameBytes}B (20ms PCMU) · RMS: <strong>{mulawStats.dbfs} dBFS</strong> · ZCR:{' '}
              <strong>{mulawStats.zcr}</strong> · VAD:{' '}
              <strong style={{ color: mulawStats.isSpeech ? '#86efac' : '#b0a38e' }}>
                {mulawStats.isSpeech ? 'SPEECH -> emit clear' : 'SILENCE'}
              </strong>
            </div>
          </section>

          <section className="panel">
            <h2 className="panel-title">
              <span>Generated TwiML Webhook Response</span>
              <div style={{ display: 'flex', gap: 6 }}>
                <button
                  type="button"
                  className={`btn btn-sm ${twimlMode === 'relay' ? 'btn-brass' : ''}`}
                  onClick={() => setTwimlMode('relay')}
                >
                  ConversationRelay
                </button>
                <button
                  type="button"
                  className={`btn btn-sm ${twimlMode === 'stream' ? 'btn-brass' : ''}`}
                  onClick={() => setTwimlMode('stream')}
                >
                  Media Streams
                </button>
              </div>
            </h2>
            <pre className="code-box">{buildTwimlPreview(twimlMode, caseId, backendUrl)}</pre>

            <h2 className="panel-title" style={{ marginTop: 18 }}>
              <span>
                <PhoneForwarded size={15} style={{ verticalAlign: 'middle', marginRight: 6 }} />
                Outbound Judge Call Trigger
              </span>
            </h2>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              <input
                className="input mono"
                value={backendUrl}
                onChange={(e) => setBackendUrl(e.target.value)}
                placeholder="https://your-service.onrender.com"
                aria-label="Backend base URL"
              />
              <div style={{ display: 'flex', gap: 8 }}>
                <input
                  className="input mono"
                  style={{ flex: 1 }}
                  value={judgePhone}
                  onChange={(e) => setJudgePhone(e.target.value)}
                  placeholder="+14155550199"
                  aria-label="Phone number to call"
                />
                <button type="button" className="btn btn-brass" onClick={() => void handleOutboundTrigger()}>
                  Call My Phone
                </button>
              </div>
              {outboundReceipt && <pre className="code-box">{outboundReceipt}</pre>}
            </div>
          </section>
        </div>
      )}

      <footer className="footer">
        <span>Switchboard 1947 · Twilio Voice AI Hackathon — Track 2: The Voice-First NPC · MIT License</span>
        <span style={{ fontFamily: 'var(--mono)' }}>
          Python 3 Dual-Transport (ConversationRelay + G.711 μ-law Media Streams) · Salted-SHA-256 Caller Memory
        </span>
      </footer>
    </div>
  );
}
