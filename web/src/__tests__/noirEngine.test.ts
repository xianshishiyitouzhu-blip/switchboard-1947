import { describe, expect, it } from 'vitest';
import {
  buildTwimlPreview,
  CASES,
  createSession,
  dialDtmf,
  sendPrompt,
  triggerBargeIn,
} from '../lib/noirEngine';
import { computeSampleMulawStats } from '../lib/vintageAudio';

describe('noirEngine (parity with Python Switchboard 1947 engine)', () => {
  it('exposes 3 distinct replayable mystery cases with 3 different culprits', () => {
    expect(CASES).toHaveLength(3);
    const culprits = new Set(CASES.map((c) => c.culpritId));
    expect(culprits).toEqual(new Set(['clara', 'victor', 'arthur']));
  });

  it('triggers divergent barge-in psychology on Victor (rattles) vs Clara (hardens)', () => {
    let s = createSession('case-408').state;
    s = dialDtmf(s, '4').state;
    const vOut = triggerBargeIn(s, 'I stayed right at these keys', 410);
    expect(vOut.eventKind).toBe('barge_in_slip');
    expect(vOut.unlockedClues).toContain('victor_slip');
    expect(vOut.state.charStates['4'].alibiStatus).toBe('shaken');
    expect(vOut.state.transcript.some((t) => t.interrupted && t.text.endsWith('—'))).toBe(true);

    s = dialDtmf(vOut.state, '6').state;
    const beforeTrust = s.charStates['6'].trust;
    const cOut = triggerBargeIn(s, 'I rode the elevator', 260);
    expect(cOut.eventKind).toBe('barge_in_reaction');
    expect(cOut.unlockedClues).toEqual([]);
    expect(cOut.state.charStates['6'].trust).toBe(beforeTrust - 14);
  });

  it('completes Case 408 with Rank S, contradiction edge, *9 rotary knock, and callback memory', () => {
    let s = createSession('case-408').state;
    const logOut = sendPrompt(s, 'Check the elevator log');
    expect(logOut.unlockedClues).toContain('elevator_log');

    s = sendPrompt(logOut.state, 'connect clara').state;
    expect(s.activeExt).toBe('6');
    const crackOut = sendPrompt(s, 'The elevator jammed at 23:18!');
    expect(crackOut.eventKind).toBe('contradiction_caught');
    expect(crackOut.unlockedClues).toContain('cracked_alibi');
    expect(crackOut.state.contradictions).toHaveLength(1);

    // Simulate hang-up and callback
    const cb = createSession('case-408', crackOut.state);
    expect(cb.state.returningCaller).toBe(true);
    expect(cb.state.callCount).toBe(2);
    expect(cb.state.discoveredClues).toContain('cracked_alibi');

    // Secret *9 rotary knock on Arthur (Ext 8)
    s = dialDtmf(cb.state, '8').state;
    s = dialDtmf(s, '*').state;
    const knock = dialDtmf(s, '9');
    expect(knock.eventKind).toBe('secret_knock_unlocked');
    expect(knock.unlockedClues).toContain('master_pass');

    // Accuse on Ext 9 -> Rank S
    s = dialDtmf(knock.state, '9').state;
    const win = sendPrompt(s, 'Arrest Clara Sterling for the inheritance codicil!');
    expect(win.eventKind).toBe('case_solved');
    expect(win.verdict?.rank).toBe('S');
  });

  it('blocks lucky accusation with insufficient evidence and grades wrong suspect F', () => {
    let s = createSession('case-408').state;
    s = dialDtmf(s, '9').state;
    expect(sendPrompt(s, 'Arrest Clara Sterling for the will!').eventKind).toBe('insufficient_evidence');
    expect(sendPrompt(s, 'Arrest Victor Crane!').verdict?.rank).toBe('F');
  });

  it('generates valid ConversationRelay and Media Streams TwiML previews & VAD stats', () => {
    const relayXml = buildTwimlPreview('relay', 'case-408', 'https://demo.example');
    expect(relayXml).toContain('<ConversationRelay');
    expect(relayXml).toContain('wss://demo.example/ws/relay?case=case-408');

    const streamXml = buildTwimlPreview('stream', 'case-velvet', 'https://demo.example');
    expect(streamXml).toContain('<Stream ');
    expect(streamXml).toContain('wss://demo.example/ws/media?case=case-velvet');

    expect(computeSampleMulawStats('silence').isSpeech).toBe(false);
    expect(computeSampleMulawStats('speech').isSpeech).toBe(true);
  });
});
