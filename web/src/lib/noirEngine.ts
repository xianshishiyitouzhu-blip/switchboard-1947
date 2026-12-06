// Deterministic TypeScript mirror of src/switchboard/{cases,engine,twilio_sig}.py
// Powers instant standalone GitHub Pages gameplay + live Twilio wire frame inspection.

export type BargeInStyle = 'steady' | 'rattles' | 'hardens' | 'flustered';
export type UnlockMethod = 'question' | 'barge_in' | 'contradiction' | 'secret_knock';
export type PatchTone = 'ringback' | 'patch' | 'knock' | 'siren' | null;

export interface ClueDef {
  id: string;
  title: string;
  sourceExt: string;
  summary: string;
  keywords: string[];
  unlockMethod: UnlockMethod;
  contradictsExt?: string;
}

export interface CharacterDef {
  ext: string;
  id: string;
  name: string;
  role: string;
  room: string;
  voiceId: string;
  bargeInStyle: BargeInStyle;
  baseTrust: number;
  baseSuspicion: number;
  baseComposure: number;
  greeting: string;
  returningGreeting: string;
  alibiStatement: string;
  bargeInResponse: string;
  bargeInSlipClue?: string;
  bargeInSlipLine?: string;
  contradictionClueIn?: string;
  contradictionClueOut?: string;
  contradictionLine?: string;
  secretKnockClue?: string;
  secretKnockLine?: string;
  topicLines: Record<string, string>;
  fallbackLines: string[];
  suggestedPrompts: string[];
}

export interface CaseDef {
  id: string;
  title: string;
  subtitle: string;
  exchange: string;
  victimOrTarget: string;
  culpritId: string;
  culpritName: string;
  motiveKeywords: string[];
  motiveLabel: string;
  keyEvidenceIds: string[];
  briefing: string;
  closingConfession: string;
  characters: Record<string, CharacterDef>;
  clues: Record<string, ClueDef>;
}

export interface CharacterState {
  trust: number;
  suspicion: number;
  composure: number;
  alibiStatus: 'intact' | 'shaken' | 'cracked';
  timesSpoken: number;
  timesInterrupted: number;
  fallbackIdx: number;
}

export interface ContradictionEdge {
  fromClue: string;
  targetExt: string;
  targetName: string;
  unlockedClue: string;
}

export interface TranscriptEntry {
  id: number;
  role: 'npc' | 'caller' | 'system';
  speaker: string;
  ext: string;
  text: string;
  kind?: string;
  interrupted?: boolean;
  durationMs?: number;
}

export interface WireFrame {
  id: number;
  dir: 'in' | 'out';
  transport: 'relay' | 'media';
  payload: Record<string, unknown>;
}

export interface Verdict {
  solved: boolean;
  rank: 'S' | 'A' | 'B' | 'F' | 'INCOMPLETE';
  accused: string;
  culprit?: string;
  motiveMatched: boolean;
  keyEvidenceCount: number;
}

export interface SessionState {
  callSid: string;
  caseId: string;
  activeExt: string;
  dtmfBuffer: string;
  callCount: number;
  returningCaller: boolean;
  discoveredClues: string[];
  contradictions: ContradictionEdge[];
  bargeInCount: number;
  accusationAttempts: number;
  solved: boolean;
  rank: string | null;
  charStates: Record<string, CharacterState>;
  transcript: TranscriptEntry[];
  wireLog: WireFrame[];
  lastVerdict: Verdict | null;
}

export interface TurnOutcome {
  state: SessionState;
  speakerExt: string;
  speakerName: string;
  voiceId: string;
  text: string;
  eventKind: string;
  unlockedClues: string[];
  patchTone: PatchTone;
  verdict?: Verdict;
}

export const HOLLOWAY_VOICE = 'Polly.Gregory-Neural';
export const HOLLOWAY_GREETING =
  "Captain Holloway, Homicide Desk. Keep it crisp, detective — the commissioner's awake. Name the culprit and their motive right into the mouthpiece, or press 0 to patch back to Mabel's switchboard.";

export const CASES: CaseDef[] = [
  {
    id: 'case-408',
    title: 'The Room 408 Codicil',
    subtitle: 'A jammed brass elevator, a vanished inheritance, and jasmine on the back stair.',
    exchange: 'KLondike-5',
    victimOrTarget: "Elias Meridian's signed estate codicil (Room 408)",
    culpritId: 'clara',
    culpritName: 'Clara Sterling',
    motiveKeywords: ['inheritance', 'codicil', 'will', 'estate', 'retainer', 'money', 'firm'],
    motiveLabel: "Protecting her firm's inheritance retainer by swapping the unsigned codicil",
    keyEvidenceIds: ['elevator_log', 'cracked_alibi', 'master_pass', 'victor_slip', 'toll_slip'],
    briefing:
      "At 23:18 the Meridian Hotel elevator jammed between floors 3 and 4. Moments later, Room 408's safe was opened and the estate codicil vanished.",
    closingConfession:
      "Clara drops the receiver onto the mahogany desk with a hollow clack. 'Twelve years cleaning up Meridian's messes, and he wanted to sign it all away at midnight...' Squad car sirens bloom across the wet asphalt outside.",
    clues: {
      elevator_log: {
        id: 'elevator_log',
        title: 'Jammed Elevator Log (23:18)',
        sourceExt: '0',
        summary: 'Brass elevator stuck between floors 3 and 4 from 23:18 to 23:29.',
        keywords: ['elevator', 'log', 'switchboard', 'jam', '23:18', 'time', 'call'],
        unlockMethod: 'question',
        contradictsExt: '6',
      },
      toll_slip: {
        id: 'toll_slip',
        title: 'Long-Distance Toll Slip',
        sourceExt: '0',
        summary: 'Room 406 rang a county notary at 23:05 asking what voids a witness signature.',
        keywords: ['toll', 'notary', '406', 'clara', 'slip', 'trunk'],
        unlockMethod: 'question',
        contradictsExt: '6',
      },
      torn_sheet: {
        id: 'torn_sheet',
        title: 'Torn Nocturne Sheet Music',
        sourceExt: '4',
        summary: "Victor's cuff tore a piano chart caught near Room 408's transom.",
        keywords: ['piano', 'music', 'sheet', 'alibi', 'playing', 'song', '404'],
        unlockMethod: 'question',
      },
      victor_slip: {
        id: 'victor_slip',
        title: 'Jasmine Perfume Slip (Barge-In)',
        sourceExt: '4',
        summary: 'Rattled mid-sentence, Victor admitted smelling jasmine perfume rushing down the stair at 23:21.',
        keywords: ['jasmine', 'perfume', 'stair', 'corridor'],
        unlockMethod: 'barge_in',
        contradictsExt: '6',
      },
      wax_seal: {
        id: 'wax_seal',
        title: 'Melted Burgundy Wax Seal',
        sourceExt: '6',
        summary: 'Clara drafted the codicil at ten and claims she rode the elevator at 23:20.',
        keywords: ['will', 'codicil', 'estate', 'wax', 'seal', 'document', 'alibi'],
        unlockMethod: 'question',
      },
      cracked_alibi: {
        id: 'cracked_alibi',
        title: 'Cracked Elevator Alibi',
        sourceExt: '6',
        summary: 'Confronted with the 23:18 jam, Clara admitted taking the service stair past 408.',
        keywords: ['elevator', '23:18', 'jam', 'notary', 'jasmine', 'perfume', 'stairs'],
        unlockMethod: 'contradiction',
      },
      master_pass: {
        id: 'master_pass',
        title: 'Signed Service-Stair Pass (*9)',
        sourceExt: '8',
        summary: 'Clara paid Arthur $50 at 23:16 to borrow the Room 408 duplicate passkey.',
        keywords: ['key', 'pass', 'duplicate', 'door', 'knock', 'linen'],
        unlockMethod: 'secret_knock',
      },
    },
    characters: {
      '0': {
        ext: '0',
        id: 'mabel',
        name: 'Mabel Vance',
        role: 'Night Switchboard Operator',
        room: 'Lobby Cord-Board',
        voiceId: 'Polly.Joanna-Neural',
        bargeInStyle: 'steady',
        baseTrust: 58,
        baseSuspicion: 10,
        baseComposure: 88,
        greeting:
          "Meridian Switchboard, Klondike Five. Rainy Tuesday, eleven-forty-two. Look, Mac — Room 408 went quiet after the elevator jammed. Ask about the call log, or dial 4 (Victor), 6 (Clara), 8 (Arthur), or 9 (Captain Holloway).",
        returningGreeting:
          "Back on my line, detective? Rain's still hammering the awning, and I kept your dossier slips clipped beside the pegboard. Dial 4, 6, 8, or 9 — or press # for a recap.",
        alibiStatement: "I don't leave this stool between ten and six. Plugs don't patch themselves.",
        bargeInResponse: 'Easy with the wire, sweetheart — cut me off all you like, the pegboard still remembers.',
        topicLines: {
          elevator_log:
            "Check the brass board: the elevator jammed between three and four at 23:18 sharp, didn't budge until 23:29. Anyone claiming they rode the lift at twenty past is selling fog.",
          toll_slip:
            'At 23:05, Room 406 — Sterling, the estate lawyer — placed a rush toll call to a county notary asking what voids a witness signature.',
        },
        fallbackLines: [
          'Try asking about the elevator log or the Room 406 toll slip. Or dial 4, 6, or 8 to patch straight through.',
          'Arthur on extension 8 gets jittery. Dial star-nine (*9) on his line — our old night-shift knock.',
        ],
        suggestedPrompts: ['Check the elevator log', 'Any toll slip from Room 406?', 'How do I unlock Arthur?'],
      },
      '4': {
        ext: '4',
        id: 'victor',
        name: 'Victor Crane',
        role: 'Lounge Jazz Pianist',
        room: 'Room 404',
        voiceId: 'Polly.Matthew-Neural',
        bargeInStyle: 'rattles',
        baseTrust: 44,
        baseSuspicion: 42,
        baseComposure: 45,
        greeting:
          'Yeah? Room 404 — Crane speaking. If this is about the upright piano, I was rehearsing a slow nocturne past eleven. Wait — who put you on the house wire?',
        returningGreeting: "You again? Look, my hands are shaking enough already — I don't know what happened inside 408.",
        alibiStatement:
          'I stayed right at these keys from eleven straight through midnight, running arpeggios, never stepped a shoe past my own threshold, swear on my Steinway—',
        bargeInResponse: 'Whoa—hey, stop cutting across me! You make me sound guilty just breathing on the line!',
        bargeInSlipClue: 'victor_slip',
        bargeInSlipLine:
          "Alright, alright, quit barking over me! I opened my door at 23:21 for a smoke—fine! I didn't touch 408, I just caught heavy jasmine perfume flying past the service stair door. Same perfume Sterling wears in the lounge!",
        topicLines: {
          torn_sheet:
            "Okay, maybe I paced the hall once holding my nocturne chart — my cuff snagged near 408's door. Ask me my alibi if you doubt my tempo!",
        },
        fallbackLines: ['Ask about the piano sheet music or my alibi — and try not to interrupt my cadence.'],
        suggestedPrompts: ['Give me your alibi (then hit BARGE-IN!)', 'Explain the torn piano sheet music'],
      },
      '6': {
        ext: '6',
        id: 'clara',
        name: 'Clara Sterling',
        role: 'Estate Attorney',
        room: 'Room 406',
        voiceId: 'Polly.Amy-Neural',
        bargeInStyle: 'hardens',
        baseTrust: 38,
        baseSuspicion: 55,
        baseComposure: 82,
        greeting:
          'Sterling. Room 406. It is nearly midnight, so unless you carry a warrant signed in ink, state your business cleanly and keep your voice off mine.',
        returningGreeting: 'Back again? I trust you brought actual evidence rather than hotel gossip.',
        alibiStatement:
          'I rode the elevator straight down to the lobby mezzanine at 23:20 to fetch my briefcase and returned at 23:27. Everything was sealed in burgundy wax before ten.',
        bargeInResponse: 'Do not interrupt counsel mid-sentence. That tone just cost you whatever goodwill you had left.',
        contradictionClueIn: 'elevator_log',
        contradictionClueOut: 'cracked_alibi',
        contradictionLine:
          "...Quiet for a second. Fine — Mabel's brass box caught the jam at 23:18, did it? I used the back stair to step past 408 with the unsigned codicil — Meridian threatened to cut my firm's entire inheritance retainer tonight!",
        topicLines: {
          wax_seal:
            'Yes, I drafted the estate codicil sealed in burgundy wax at ten. At 23:20 I rode the elevator down to the lobby for stationery. Completely routine.',
        },
        fallbackLines: ['Check your facts before calling Room 406. My elevator ride at 23:20 stands unless proven otherwise.'],
        suggestedPrompts: ['Tell me about the codicil & alibi', 'The elevator jammed at 23:18!'],
      },
      '8': {
        ext: '8',
        id: 'arthur',
        name: 'Arthur Bell',
        role: 'Night Bellman',
        room: 'Service Desk 408-B',
        voiceId: 'Polly.Brian-Neural',
        bargeInStyle: 'flustered',
        baseTrust: 45,
        baseSuspicion: 25,
        baseComposure: 52,
        greeting:
          "S-service desk, bellman Arthur speaking. Keep it low, sir — the corridor echoes like a church. I can't lose this job over rich folks' secrets.",
        returningGreeting: 'Is that still you, detective? I never saw nothing unless I know I can trust you.',
        alibiStatement: 'I was folding towels behind the linen cage all quarter-hour, sir, honest.',
        bargeInResponse: 'S-sorry sir! Please don’t shout down the receiver, my nerves are shot.',
        secretKnockClue: 'master_pass',
        secretKnockLine:
          'Wait — star-nine... Mabel gave you the night-shift knock! Listen close: at 23:16 Miss Sterling slipped me a crisp fifty and borrowed the Room 408 duplicate passkey from the linen board. She signed the slip in trembling ink!',
        topicLines: {
          master_pass:
            "I promised I wouldn't say who borrowed the duplicate key. Dial star-nine (*9) or give me your word you'll keep me safe.",
        },
        fallbackLines: ['Please ask gently and promise to protect me — or dial *9 on the keypad.'],
        suggestedPrompts: ['Please, I promise to protect you', 'Who borrowed the duplicate key?'],
      },
    },
  },
  {
    id: 'case-velvet',
    title: 'The Velvet Saxophone Heist',
    subtitle: 'A missing gold Selmer, a midnight bookie deadline, and coat-check stub #77.',
    exchange: 'KLondike-5',
    victimOrTarget: 'Custom 1939 Gold Selmer Balanced Action Saxophone',
    culpritId: 'victor',
    culpritName: 'Victor Crane',
    motiveKeywords: ['gambling', 'debt', 'bookie', 'sal', 'money', 'tracks', 'marker'],
    motiveLabel: 'Paying off a $4,000 gambling debt to a South Side bookie by sunrise',
    keyEvidenceIds: ['pawn_call', 'victor_cracked', 'victor_bookie_slip', 'coat_ticket'],
    briefing: 'During intermission at the Velvet Lounge, the headliner’s custom gold Selmer disappeared.',
    closingConfession:
      'Victor slumps over the upright keys, striking one mournful minor chord before surrendering coat-check stub #77.',
    clues: {
      pawn_call: {
        id: 'pawn_call',
        title: 'Bookie Trunk Call (22:48)',
        sourceExt: '0',
        summary: 'Room 404 rang a South Side bookie at 22:48 begging until midnight.',
        keywords: ['bookie', 'call', 'log', '404', 'debt', 'gambling', 'victor'],
        unlockMethod: 'question',
        contradictsExt: '4',
      },
      stage_key: {
        id: 'stage_key',
        title: 'Bandstand Latch Scratch',
        sourceExt: '0',
        summary: 'Rosin dust and fresh brass scratches on the Velvet Room cabinet.',
        keywords: ['cabinet', 'latch', 'stage', 'rosin', 'bandstand'],
        unlockMethod: 'question',
      },
      piano_case: {
        id: 'piano_case',
        title: 'Oversized Gladwell Trunk',
        sourceExt: '4',
        summary: 'Victor hauled an extra leather trunk out right after the last set.',
        keywords: ['case', 'trunk', 'alibi', 'set', 'velvet', 'saxophone'],
        unlockMethod: 'question',
      },
      victor_bookie_slip: {
        id: 'victor_bookie_slip',
        title: 'Gambling Marker Slip (Barge-In)',
        sourceExt: '4',
        summary: 'Interrupted mid-excuse, Victor blurted he owed Sal $4,000 by sunrise.',
        keywords: ['owe', 'sal', 'debt', 'marker'],
        unlockMethod: 'barge_in',
      },
      victor_cracked: {
        id: 'victor_cracked',
        title: 'Pawned Gold Selmer Serial',
        sourceExt: '4',
        summary: 'Confronted with the 22:48 bookie log, Victor admitted stashing the horn in the coat check.',
        keywords: ['bookie', '22:48', 'debt', '404', 'gambling', 'log'],
        unlockMethod: 'contradiction',
      },
      insurance_rider: {
        id: 'insurance_rider',
        title: "Unsigned Lloyd's Rider",
        sourceExt: '6',
        summary: 'Clara confirms the horn was uninsured — ruling out owner insurance fraud.',
        keywords: ['insurance', 'policy', 'club', 'owner', 'rider'],
        unlockMethod: 'question',
      },
      coat_ticket: {
        id: 'coat_ticket',
        title: 'Coat-Check Stub #77 (*9)',
        sourceExt: '8',
        summary: 'Victor checked a heavy velvet-lined horn case under a fake name at 23:12.',
        keywords: ['ticket', 'stub', 'coat', 'check', 'case'],
        unlockMethod: 'secret_knock',
      },
    },
    characters: {
      '0': {
        ext: '0',
        id: 'mabel',
        name: 'Mabel Vance',
        role: 'Night Switchboard Operator',
        room: 'Lobby Cord-Board',
        voiceId: 'Polly.Joanna-Neural',
        bargeInStyle: 'steady',
        baseTrust: 60,
        baseSuspicion: 8,
        baseComposure: 90,
        greeting:
          'Meridian Switchboard. The gold Selmer saxophone vanished from the Velvet Lounge right before the encore! Ask about my call log, or dial 4 (Victor), 6 (Clara), 8 (Arthur), 9 (Holloway).',
        returningGreeting: 'Still chasing that gold horn, detective? Dial 4, 6, 8, or 9.',
        alibiStatement: 'Busy patching jazz fans to taxis all evening.',
        bargeInResponse: 'Hold your horses, Mac — I talk fast enough without static.',
        topicLines: {
          pawn_call: 'At 22:48 Room 404 — Victor Crane — rang a South Side bookie begging until midnight to cover a gambling debt.',
          stage_key: 'Stage guard saw fresh brass scratches and rosin dust along the Velvet Lounge cabinet lock.',
        },
        fallbackLines: ['Ask about the Room 404 bookie call log or the bandstand cabinet.'],
        suggestedPrompts: ['Check the bookie call log', 'Inspect the bandstand cabinet'],
      },
      '4': {
        ext: '4',
        id: 'victor',
        name: 'Victor Crane',
        role: 'Lounge Jazz Pianist',
        room: 'Room 404',
        voiceId: 'Polly.Matthew-Neural',
        bargeInStyle: 'rattles',
        baseTrust: 40,
        baseSuspicion: 55,
        baseComposure: 38,
        greeting: "Room 404! Look, losing a Selmer breaks my heart too — don't pin the lounge lock on the piano guy.",
        returningGreeting: "Why do you keep ringing 404? I've got a late set to prep!",
        alibiStatement: "My pockets are clean, zero debts, zero calls out tonight, just tuning charts inside my trunk—",
        bargeInResponse: 'Hey—wait—quit slamming over my sentence!',
        bargeInSlipClue: 'victor_bookie_slip',
        bargeInSlipLine:
          "Fine! Quit yelling — yes, I owe Sal four grand on the tracks by sunrise, alright?! Doesn't mean I fenced the horn!",
        contradictionClueIn: 'pawn_call',
        contradictionClueOut: 'victor_cracked',
        contradictionLine:
          "Mabel logged that 22:48 call? ...Lord, I'm cooked. I hid the gold Selmer in the coat check to buy one night with Sal!",
        topicLines: {
          piano_case: 'That oversized leather trunk? Just metronomes and spare charts.',
        },
        fallbackLines: ['Ask about my trunk or my alibi!'],
        suggestedPrompts: ['What is your alibi? (then BARGE-IN!)', 'You called a bookie at 22:48!'],
      },
      '6': {
        ext: '6',
        id: 'clara',
        name: 'Clara Sterling',
        role: 'Estate Attorney',
        room: 'Room 406',
        voiceId: 'Polly.Amy-Neural',
        bargeInStyle: 'hardens',
        baseTrust: 46,
        baseSuspicion: 20,
        baseComposure: 86,
        greeting: 'Sterling, 406. If you suspect club insurance fraud, inspect the paperwork first.',
        returningGreeting: 'Still auditing the lounge heist?',
        alibiStatement: 'Reviewing club riders at my desk since ten.',
        bargeInResponse: 'Interrupt me once more and I disconnect.',
        topicLines: {
          insurance_rider: "The Lloyd's rider was never signed — zero insurance payout on that saxophone.",
        },
        fallbackLines: ['Ask about the insurance rider.'],
        suggestedPrompts: ['Was the saxophone insured?'],
      },
      '8': {
        ext: '8',
        id: 'arthur',
        name: 'Arthur Bell',
        role: 'Night Bellman',
        room: 'Service Desk 408-B',
        voiceId: 'Polly.Brian-Neural',
        bargeInStyle: 'flustered',
        baseTrust: 48,
        baseSuspicion: 18,
        baseComposure: 54,
        greeting: 'Bell desk! Oh, sir, Victor looked pale as chalk coming past the coat room...',
        returningGreeting: 'Still holding the coat log safe, detective.',
        alibiStatement: 'Sorting hat checks at the foyer stand.',
        bargeInResponse: 'Oh! Sorry sir, you startled me!',
        secretKnockClue: 'coat_ticket',
        secretKnockLine:
          "Star-nine! Okay — stub #77! Victor Crane checked a heavy velvet-lined horn case under 'Mr. Blue' at 23:12 sharp!",
        topicLines: {
          coat_ticket: "I can't hand over a guest's coat-check stub without Mabel's star-nine (*9) knock!",
        },
        fallbackLines: ['Dial *9 on the keypad if Mabel cleared you.'],
        suggestedPrompts: ['Please protect the truth — I promise safety'],
      },
    },
  },
  {
    id: 'case-boiler',
    title: 'Midnight at the Boiler Line',
    subtitle: 'A silenced vault trunk at 23:09, white gloves stained with coal soot, and blackmail negatives.',
    exchange: 'KLondike-5',
    victimOrTarget: 'Safe-Deposit Box #19 Blackmail Negatives',
    culpritId: 'arthur',
    culpritName: 'Arthur Bell',
    motiveKeywords: ['blackmail', 'brother', 'negatives', 'photo', 'photos', 'protect'],
    motiveLabel: 'Destroying blackmail photo negatives targeting his younger brother',
    keyEvidenceIds: ['fuse_trip', 'arthur_cracked', 'soot_cuff', 'arthur_slip', 'ash_envelope'],
    briefing: 'At 23:09 trunk line #3 dropped dead and blackmail negatives disappeared from Box #19.',
    closingConfession:
      'Arthur removes his soot-stained gloves, lays the boiler key on the service counter, and quietly walks toward the lobby.',
    clues: {
      fuse_trip: {
        id: 'fuse_trip',
        title: 'Sub-Basement Trunk Drop (23:09)',
        sourceExt: '0',
        summary: 'Only the service-desk breaker box behind Arthur’s counter drops trunk #3 alone.',
        keywords: ['breaker', 'fuse', 'line', 'boiler', 'log', '23:09', 'blackout'],
        unlockMethod: 'question',
        contradictsExt: '8',
      },
      soot_cuff: {
        id: 'soot_cuff',
        title: 'Coal Soot on White Gloves',
        sourceExt: '4',
        summary: 'Victor saw Arthur scrubbing boiler coal soot off his gloves at 23:14.',
        keywords: ['gloves', 'soot', 'coal', 'arthur', 'bellman', 'saw'],
        unlockMethod: 'question',
        contradictsExt: '8',
      },
      photo_negatives: {
        id: 'photo_negatives',
        title: 'Missing Safe-Deposit Negatives',
        sourceExt: '6',
        summary: 'Blackmail photo negatives linking Arthur’s younger brother vanished from Box #19.',
        keywords: ['photo', 'negatives', 'blackmail', 'vault', 'missing'],
        unlockMethod: 'question',
      },
      arthur_slip: {
        id: 'arthur_slip',
        title: 'Boiler Key Slip (Barge-In)',
        sourceExt: '8',
        summary: 'Startled mid-sentence, Arthur admitted keeping an unregistered basement key.',
        keywords: ['basement', 'key', 'darkroom'],
        unlockMethod: 'barge_in',
      },
      arthur_cracked: {
        id: 'arthur_cracked',
        title: 'Confessed Breaker Sabotage',
        sourceExt: '8',
        summary: 'Confronted with the 23:09 breaker drop, Arthur confessed pulling trunk #3 to burn the blackmail.',
        keywords: ['breaker', 'fuse', '23:09', 'soot', 'gloves', 'coal', 'trunk'],
        unlockMethod: 'contradiction',
      },
      ash_envelope: {
        id: 'ash_envelope',
        title: 'Charred Manila Envelope (*9)',
        sourceExt: '8',
        summary: 'Hidden behind boiler gauge #4 — the last unburned frame.',
        keywords: ['ash', 'envelope', 'gauge'],
        unlockMethod: 'secret_knock',
      },
    },
    characters: {
      '0': {
        ext: '0',
        id: 'mabel',
        name: 'Mabel Vance',
        role: 'Night Switchboard Operator',
        room: 'Lobby Cord-Board',
        voiceId: 'Polly.Joanna-Neural',
        bargeInStyle: 'steady',
        baseTrust: 58,
        baseSuspicion: 10,
        baseComposure: 88,
        greeting:
          'Meridian Switchboard. Trunk line three blinked dead at 23:09 sharp — someone killed the vault alarm! Ask about the breaker log, or dial 4, 6, 8, or 9.',
        returningGreeting: 'Boiler’s still hissing downstairs, detective. Dial 4, 6, 8, or 9.',
        alibiStatement: 'Watching every lamp on the pegboard when #3 dropped.',
        bargeInResponse: 'Save the static for the breaker room, Mac.',
        topicLines: {
          fuse_trip:
            'At 23:09 trunk line three went dark while lobby lamps stayed lit. Only the service-desk breaker behind Arthur’s counter controls that circuit.',
        },
        fallbackLines: ['Ask about the 23:09 breaker drop.'],
        suggestedPrompts: ['Check the 23:09 breaker log'],
      },
      '4': {
        ext: '4',
        id: 'victor',
        name: 'Victor Crane',
        role: 'Lounge Jazz Pianist',
        room: 'Room 404',
        voiceId: 'Polly.Matthew-Neural',
        bargeInStyle: 'rattles',
        baseTrust: 50,
        baseSuspicion: 15,
        baseComposure: 55,
        greeting: 'Room 404. Even my radio blinked at 23:09 — stepped downstairs for ice and bumped straight into the bellman.',
        returningGreeting: 'Check Arthur’s gloves yet, detective?',
        alibiStatement: 'Grabbing ice by the stairs when the lamps blinked.',
        bargeInResponse: "Hey, I'm on your side this time!",
        topicLines: {
          soot_cuff: 'At 23:14 Arthur was scrubbing fresh black coal soot off his white bellman gloves outside the boiler door.',
        },
        fallbackLines: ['Ask what I saw on Arthur’s gloves.'],
        suggestedPrompts: ['What did you see on Arthur’s gloves?'],
      },
      '6': {
        ext: '6',
        id: 'clara',
        name: 'Clara Sterling',
        role: 'Estate Attorney',
        room: 'Room 406',
        voiceId: 'Polly.Amy-Neural',
        bargeInStyle: 'hardens',
        baseTrust: 44,
        baseSuspicion: 22,
        baseComposure: 85,
        greeting: 'Sterling, 406. During the blackout someone opened sub-basement Box #19.',
        returningGreeting: 'Have you recovered the envelope?',
        alibiStatement: 'On the phone with Chicago dispatch when line three died.',
        bargeInResponse: 'Keep your voice steady and do not talk over me.',
        topicLines: {
          photo_negatives: "Blackmail photo negatives linking a dockworker witness — Arthur's younger brother — vanished from Box #19.",
        },
        fallbackLines: ['Ask about the missing vault negatives.'],
        suggestedPrompts: ['What vanished from Box 19?'],
      },
      '8': {
        ext: '8',
        id: 'arthur',
        name: 'Arthur Bell',
        role: 'Night Bellman',
        room: 'Service Desk 408-B',
        voiceId: 'Polly.Brian-Neural',
        bargeInStyle: 'flustered',
        baseTrust: 36,
        baseSuspicion: 58,
        baseComposure: 40,
        greeting: 'S-service desk! No sir, I never go down by the boiler — spiders give me the chills!',
        returningGreeting: 'Please sir, my gloves are spotless...',
        alibiStatement: "Never touched the breaker, never went down near the boiler, haven't got a key anyway—",
        bargeInResponse: 'Ack—please don’t cut in so fast!',
        bargeInSlipClue: 'arthur_slip',
        bargeInSlipLine: 'Okay, okay! Stop! I do have an old copy of the basement key — my foreman forgot to collect it!',
        contradictionClueIn: 'fuse_trip',
        contradictionClueOut: 'arthur_cracked',
        contradictionLine:
          'Oh god... Mabel knew it was the service-desk breaker at 23:09! They were blackmailing my kid brother with those negatives!',
        secretKnockClue: 'ash_envelope',
        secretKnockLine:
          'Star-nine... the charred manila envelope is tucked right behind boiler gauge #4.',
        topicLines: {},
        fallbackLines: ["I don't know anything about any 23:09 breaker or coal soot!"],
        suggestedPrompts: ['Give me your alibi (then BARGE-IN!)', 'Mabel logged the breaker trip at 23:09!'],
      },
    },
  },
];

export function getCaseById(caseId: string): CaseDef {
  return CASES.find((c) => c.id === caseId) ?? CASES[0];
}

function clamp(n: number, lo = 0, hi = 100): number {
  return Math.max(lo, Math.min(hi, n));
}

function cloneSession(s: SessionState): SessionState {
  return {
    ...s,
    discoveredClues: [...s.discoveredClues],
    contradictions: s.contradictions.map((e) => ({ ...e })),
    charStates: Object.fromEntries(
      Object.entries(s.charStates).map(([k, v]) => [k, { ...v }]),
    ),
    transcript: [...s.transcript],
    wireLog: [...s.wireLog],
  };
}

function pushWire(
  s: SessionState,
  dir: 'in' | 'out',
  transport: 'relay' | 'media',
  payload: Record<string, unknown>,
): void {
  s.wireLog.unshift({ id: s.wireLog.length + 1, dir, transport, payload });
  if (s.wireLog.length > 40) s.wireLog.length = 40;
}

function pushLine(
  s: SessionState,
  role: 'npc' | 'caller' | 'system',
  speaker: string,
  text: string,
  kind?: string,
): void {
  s.transcript.push({ id: s.transcript.length + 1, role, speaker, ext: s.activeExt, text, kind });
}

export function createSession(caseId: string, prev?: Partial<SessionState>): TurnOutcome {
  const c = getCaseById(caseId);
  const returning = Boolean(prev && (prev.callCount ?? 0) >= 1);
  const charStates: Record<string, CharacterState> = {};
  for (const [ext, ch] of Object.entries(c.characters)) {
    const saved = prev?.charStates?.[ext];
    charStates[ext] = saved
      ? { ...saved }
      : {
          trust: ch.baseTrust,
          suspicion: ch.baseSuspicion,
          composure: ch.baseComposure,
          alibiStatus: 'intact',
          timesSpoken: 0,
          timesInterrupted: 0,
          fallbackIdx: 0,
        };
  }
  const s: SessionState = {
    callSid: `CA-${Math.random().toString(16).slice(2, 10).toUpperCase()}`,
    caseId: c.id,
    activeExt: '0',
    dtmfBuffer: '',
    callCount: (prev?.callCount ?? 0) + 1,
    returningCaller: returning,
    discoveredClues: (prev?.discoveredClues ?? []).filter((id) => Boolean(c.clues[id])),
    contradictions: prev?.contradictions ? [...prev.contradictions] : [],
    bargeInCount: prev?.bargeInCount ?? 0,
    accusationAttempts: prev?.accusationAttempts ?? 0,
    solved: Boolean(prev?.solved),
    rank: prev?.rank ?? null,
    charStates,
    transcript: [],
    wireLog: [],
    lastVerdict: null,
  };

  const mabel = c.characters['0'];
  const greeting = returning ? mabel.returningGreeting : mabel.greeting;
  s.charStates['0'].timesSpoken += 1;
  pushWire(s, 'in', 'relay', {
    type: 'setup',
    callSid: s.callSid,
    from: 'sha256:caller_pseudonym',
    customParameters: { caseId: c.id, exchange: c.exchange },
  });
  pushWire(s, 'out', 'media', {
    event: 'media',
    streamSid: `MZ-${s.callSid.slice(3)}`,
    media: { payload: '440+480Hz ringback (4x160B PCMU)' },
  });
  pushWire(s, 'out', 'relay', { type: 'text', token: greeting, last: true });
  pushLine(s, 'npc', mabel.name, greeting, returning ? 'returning_greeting' : 'greeting');

  return {
    state: s,
    speakerExt: '0',
    speakerName: mabel.name,
    voiceId: mabel.voiceId,
    text: greeting,
    eventKind: returning ? 'returning_greeting' : 'greeting',
    unlockedClues: [],
    patchTone: 'ringback',
  };
}

export function dialDtmf(prev: SessionState, digit: string): TurnOutcome {
  const c = getCaseById(prev.caseId);
  const s = cloneSession(prev);
  pushWire(s, 'in', 'relay', { type: 'dtmf', digit });

  if (s.dtmfBuffer === '*') {
    const code = `*${digit}`;
    s.dtmfBuffer = '';
    if (code === '*9') {
      const ch = c.characters[s.activeExt];
      if (ch && ch.secretKnockClue && ch.secretKnockLine) {
        const unlocked: string[] = [];
        s.charStates[ch.ext].trust = clamp(s.charStates[ch.ext].trust + 25);
        if (!s.discoveredClues.includes(ch.secretKnockClue)) {
          s.discoveredClues.push(ch.secretKnockClue);
          unlocked.push(ch.secretKnockClue);
        }
        pushLine(s, 'system', 'Switchboard', 'Secret rotary knock (*9) recognized!');
        pushLine(s, 'npc', ch.name, ch.secretKnockLine, 'secret_knock');
        pushWire(s, 'out', 'relay', { type: 'text', token: ch.secretKnockLine, last: true });
        return {
          state: s,
          speakerExt: ch.ext,
          speakerName: ch.name,
          voiceId: ch.voiceId,
          text: ch.secretKnockLine,
          eventKind: 'secret_knock_unlocked',
          unlockedClues: unlocked,
          patchTone: 'knock',
        };
      }
      const msg = 'Two crisp rotary clicks echo on the line — try dialing *9 while patched to Ext. 8 (Arthur).';
      pushLine(s, 'npc', 'Mabel Vance', msg, 'operator_note');
      return { state: s, speakerExt: s.activeExt, speakerName: 'Mabel Vance', voiceId: c.characters['0'].voiceId, text: msg, eventKind: 'operator_note', unlockedClues: [], patchTone: null };
    }
    if (code === '*0') {
      const ch = c.characters[s.activeExt];
      const text = ch ? ch.greeting : HOLLOWAY_GREETING;
      const name = ch ? ch.name : 'Captain Holloway';
      pushLine(s, 'npc', name, text, 'replay');
      return { state: s, speakerExt: s.activeExt, speakerName: name, voiceId: ch ? ch.voiceId : HOLLOWAY_VOICE, text, eventKind: 'replay', unlockedClues: [], patchTone: null };
    }
  }

  if (digit === '*') {
    s.dtmfBuffer = '*';
    const msg = 'Click… waiting for second star-code digit (press 9 for *9 night-shift knock, or 0 to replay).';
    pushLine(s, 'system', 'Switchboard', msg);
    return { state: s, speakerExt: s.activeExt, speakerName: 'Switchboard Relay', voiceId: c.characters['0'].voiceId, text: msg, eventKind: 'dtmf_prefix', unlockedClues: [], patchTone: null };
  }

  if (digit === '#') {
    const titles = s.discoveredClues.map((id) => c.clues[id]?.title).filter(Boolean);
    const msg =
      titles.length === 0
        ? `Pegboard recap for ${c.title}: zero clues pinned yet. Ask Mabel about the call log, then dial 4, 6, or 8.`
        : `Pegboard recap (${titles.length}/${Object.keys(c.clues).length} clues, ${s.contradictions.length} contradictions): ${titles.join('; ')}. Dial 9 to accuse.`;
    pushLine(s, 'npc', 'Mabel Vance', msg, 'recap');
    pushWire(s, 'out', 'relay', { type: 'text', token: msg, last: true });
    return { state: s, speakerExt: s.activeExt, speakerName: 'Mabel Vance (whisper)', voiceId: c.characters['0'].voiceId, text: msg, eventKind: 'dossier_recap', unlockedClues: [], patchTone: null };
  }

  if (c.characters[digit]) {
    s.activeExt = digit;
    const ch = c.characters[digit];
    const st = s.charStates[digit];
    const text = st.timesSpoken > 0 ? ch.returningGreeting : ch.greeting;
    st.timesSpoken += 1;
    pushLine(s, 'system', 'Switchboard', `Patched line to Ext. ${digit} — ${ch.name} (${ch.room})`);
    pushLine(s, 'npc', ch.name, text, 'patch');
    pushWire(s, 'out', 'media', { event: 'mark', mark: { name: `dtmf_${digit}_ext_${digit}` } });
    pushWire(s, 'out', 'relay', { type: 'text', token: text, last: true });
    return { state: s, speakerExt: digit, speakerName: ch.name, voiceId: ch.voiceId, text, eventKind: 'extension_patched', unlockedClues: [], patchTone: 'patch' };
  }

  if (digit === '9') {
    s.activeExt = '9';
    pushLine(s, 'system', 'Switchboard', 'Patched line to Ext. 9 — Captain Holloway (Homicide Desk)');
    pushLine(s, 'npc', 'Captain Holloway', HOLLOWAY_GREETING, 'patch');
    pushWire(s, 'out', 'relay', { type: 'text', token: HOLLOWAY_GREETING, last: true });
    return { state: s, speakerExt: '9', speakerName: 'Captain Holloway', voiceId: HOLLOWAY_VOICE, text: HOLLOWAY_GREETING, eventKind: 'extension_patched', unlockedClues: [], patchTone: 'patch' };
  }

  const note = `Extension ${digit} is dark. Active rooms: 0 (Mabel), 4 (Victor), 6 (Clara), 8 (Arthur), 9 (Holloway).`;
  pushLine(s, 'npc', 'Mabel Vance', note, 'operator_note');
  return { state: s, speakerExt: s.activeExt, speakerName: 'Mabel Vance', voiceId: c.characters['0'].voiceId, text: note, eventKind: 'operator_note', unlockedClues: [], patchTone: null };
}

export function sendPrompt(prev: SessionState, rawText: string): TurnOutcome {
  const text = rawText.trim();
  const c = getCaseById(prev.caseId);
  const s = cloneSession(prev);
  if (!text) {
    return { state: s, speakerExt: s.activeExt, speakerName: 'Mabel Vance', voiceId: c.characters['0'].voiceId, text: 'Static on the line — say that again.', eventKind: 'operator_note', unlockedClues: [], patchTone: null };
  }

  const low = text.toLowerCase();
  pushWire(s, 'in', 'relay', { type: 'prompt', voicePrompt: text, lang: 'en-US', last: true });
  pushLine(s, 'caller', 'Detective (Caller)', text);

  // Voice transfer shortcuts
  const transfers: [string, string[]][] = [
    ['0', ['back to mabel', 'connect mabel', 'extension 0', 'switchboard']],
    ['4', ['connect victor', 'patch victor', 'room 404', 'extension 4']],
    ['6', ['connect clara', 'patch clara', 'room 406', 'extension 6']],
    ['8', ['connect arthur', 'patch arthur', 'bellman', 'extension 8']],
    ['9', ['captain holloway', 'homicide', 'extension 9', 'ready to accuse']],
  ];
  for (const [ext, kws] of transfers) {
    if (ext !== s.activeExt && kws.some((k) => low.includes(k))) {
      return dialDtmf(s, ext);
    }
  }

  if (s.activeExt === '9') {
    return evaluateAccusation(s, c, text);
  }

  const ch = c.characters[s.activeExt];
  const st = s.charStates[s.activeExt];
  st.timesSpoken += 1;
  const unlocked: string[] = [];

  if (['please', 'promise', 'protect', 'safe', 'word', 'trust'].some((w) => low.includes(w))) {
    st.trust = clamp(st.trust + 10);
    if (ch.secretKnockClue && ch.secretKnockLine && st.trust >= 60 && !s.discoveredClues.includes(ch.secretKnockClue)) {
      s.discoveredClues.push(ch.secretKnockClue);
      unlocked.push(ch.secretKnockClue);
      const reply = `You kept your voice gentle and gave me your word… alright, detective. ${ch.secretKnockLine}`;
      pushLine(s, 'npc', ch.name, reply, 'trust_unlock');
      pushWire(s, 'out', 'relay', { type: 'text', token: reply, last: true });
      return { state: s, speakerExt: ch.ext, speakerName: ch.name, voiceId: ch.voiceId, text: reply, eventKind: 'trust_unlocked', unlockedClues: unlocked, patchTone: 'knock' };
    }
  }

  // Contradiction check
  if (ch.contradictionClueIn && ch.contradictionClueOut && ch.contradictionLine) {
    const outDef = c.clues[ch.contradictionClueOut];
    if (s.discoveredClues.includes(ch.contradictionClueIn) && outDef?.keywords.some((k) => low.includes(k))) {
      if (!s.discoveredClues.includes(ch.contradictionClueOut)) {
        s.discoveredClues.push(ch.contradictionClueOut);
        unlocked.push(ch.contradictionClueOut);
        s.contradictions.push({
          fromClue: ch.contradictionClueIn,
          targetExt: ch.ext,
          targetName: ch.name,
          unlockedClue: ch.contradictionClueOut,
        });
      }
      st.alibiStatus = 'cracked';
      st.composure = clamp(st.composure - 30);
      st.suspicion = clamp(st.suspicion + 25);
      pushLine(s, 'npc', ch.name, ch.contradictionLine, 'contradiction');
      pushWire(s, 'out', 'relay', { type: 'text', token: ch.contradictionLine, last: true });
      return { state: s, speakerExt: ch.ext, speakerName: ch.name, voiceId: ch.voiceId, text: ch.contradictionLine, eventKind: 'contradiction_caught', unlockedClues: unlocked, patchTone: 'patch' };
    }
  }

  // Alibi check
  if (low.includes('alibi') || low.includes('where were you')) {
    for (const [cid, cdef] of Object.entries(c.clues)) {
      if (cdef.sourceExt === ch.ext && cdef.unlockMethod === 'question' && cdef.keywords.includes('alibi')) {
        if (!s.discoveredClues.includes(cid)) {
          s.discoveredClues.push(cid);
          unlocked.push(cid);
        }
      }
    }
    pushLine(s, 'npc', ch.name, ch.alibiStatement, 'alibi');
    pushWire(s, 'out', 'relay', { type: 'text', token: ch.alibiStatement, last: true });
    return { state: s, speakerExt: ch.ext, speakerName: ch.name, voiceId: ch.voiceId, text: ch.alibiStatement, eventKind: 'alibi_statement', unlockedClues: unlocked, patchTone: null };
  }

  // Standard topic clue lines
  for (const [cid, line] of Object.entries(ch.topicLines)) {
    const cdef = c.clues[cid];
    if (cdef && cdef.keywords.some((k) => low.includes(k))) {
      if (cdef.unlockMethod === 'question' && !s.discoveredClues.includes(cid)) {
        s.discoveredClues.push(cid);
        unlocked.push(cid);
      }
      pushLine(s, 'npc', ch.name, line, 'clue_dialogue');
      pushWire(s, 'out', 'relay', { type: 'text', token: line, last: true });
      return { state: s, speakerExt: ch.ext, speakerName: ch.name, voiceId: ch.voiceId, text: line, eventKind: unlocked.length ? 'clue_unlocked' : 'dialogue', unlockedClues: unlocked, patchTone: null };
    }
  }

  const reply = ch.fallbackLines[st.fallbackIdx % ch.fallbackLines.length] ?? ch.alibiStatement;
  st.fallbackIdx += 1;
  pushLine(s, 'npc', ch.name, reply, 'fallback');
  pushWire(s, 'out', 'relay', { type: 'text', token: reply, last: true });
  return { state: s, speakerExt: ch.ext, speakerName: ch.name, voiceId: ch.voiceId, text: reply, eventKind: 'dialogue', unlockedClues: [], patchTone: null };
}

export function triggerBargeIn(prev: SessionState, truncatedPrefix: string, durationMs: number): TurnOutcome {
  const c = getCaseById(prev.caseId);
  const s = cloneSession(prev);
  s.bargeInCount += 1;
  const cleanPrefix = truncatedPrefix.trim();

  pushWire(s, 'in', 'relay', {
    type: 'interrupt',
    utteranceUntilInterrupt: cleanPrefix || '(mid-sentence)',
    durationUntilInterruptMs: durationMs,
  });
  pushWire(s, 'out', 'media', { event: 'clear', streamSid: `MZ-${s.callSid.slice(3)}` });

  if (cleanPrefix) {
    for (let i = s.transcript.length - 1; i >= 0; i--) {
      if (s.transcript[i].role === 'npc') {
        s.transcript[i] = {
          ...s.transcript[i],
          text: `${cleanPrefix}—`,
          interrupted: true,
          durationMs,
        };
        break;
      }
    }
  }

  if (s.activeExt === '9') {
    const reply = 'Easy, detective — give me the suspect name and motive straight.';
    pushLine(s, 'npc', 'Captain Holloway', reply, 'barge_in');
    return { state: s, speakerExt: '9', speakerName: 'Captain Holloway', voiceId: HOLLOWAY_VOICE, text: reply, eventKind: 'barge_in_reaction', unlockedClues: [], patchTone: null };
  }

  const ch = c.characters[s.activeExt];
  const st = s.charStates[s.activeExt];
  st.timesInterrupted += 1;
  const unlocked: string[] = [];

  if (ch.bargeInStyle === 'rattles') {
    st.composure = clamp(st.composure - 18);
    st.suspicion = clamp(st.suspicion + 8);
    st.trust = clamp(st.trust - 4);
  } else if (ch.bargeInStyle === 'hardens') {
    st.trust = clamp(st.trust - 14);
    st.suspicion = clamp(st.suspicion + 10);
    st.composure = clamp(st.composure - 2);
  } else if (ch.bargeInStyle === 'flustered') {
    st.composure = clamp(st.composure - 16);
    st.trust = clamp(st.trust - 6);
    st.suspicion = clamp(st.suspicion + 5);
  } else {
    st.composure = clamp(st.composure - 2);
  }

  let reply = ch.bargeInResponse;
  let kind = 'barge_in_reaction';
  if (ch.bargeInSlipClue && ch.bargeInSlipLine && !s.discoveredClues.includes(ch.bargeInSlipClue) && st.composure <= 35) {
    s.discoveredClues.push(ch.bargeInSlipClue);
    unlocked.push(ch.bargeInSlipClue);
    if (st.alibiStatus === 'intact') st.alibiStatus = 'shaken';
    reply = ch.bargeInSlipLine;
    kind = 'barge_in_slip';
  }

  pushLine(s, 'system', 'Twilio Interrupt', `Barge-in @ ${durationMs}ms (${ch.bargeInStyle}) -> composure ${st.composure}, trust ${st.trust}`);
  pushLine(s, 'npc', ch.name, reply, kind);
  pushWire(s, 'out', 'relay', { type: 'text', token: reply, last: true });
  return { state: s, speakerExt: ch.ext, speakerName: ch.name, voiceId: ch.voiceId, text: reply, eventKind: kind, unlockedClues: unlocked, patchTone: unlocked.length ? 'knock' : null };
}

function evaluateAccusation(s: SessionState, c: CaseDef, rawText: string): TurnOutcome {
  const low = rawText.toLowerCase();
  s.accusationAttempts += 1;

  const aliases: Record<string, string[]> = {
    clara: ['clara', 'sterling', 'lawyer', 'attorney', '406'],
    victor: ['victor', 'crane', 'pianist', 'piano', '404'],
    arthur: ['arthur', 'bell', 'bellman', 'service'],
    mabel: ['mabel', 'vance', 'operator', 'switchboard'],
  };
  const accused = Object.entries(aliases).find(([, ws]) => ws.some((w) => low.includes(w)))?.[0];
  if (!accused) {
    const reply = 'Name the suspect (Victor Crane, Clara Sterling, or Arthur Bell) and their motive — or dial 0 to keep investigating.';
    pushLine(s, 'npc', 'Captain Holloway', reply, 'accusation_prompt');
    return { state: s, speakerExt: '9', speakerName: 'Captain Holloway', voiceId: HOLLOWAY_VOICE, text: reply, eventKind: 'accusation_prompt', unlockedClues: [], patchTone: null };
  }

  const motiveMatched = c.motiveKeywords.some((k) => low.includes(k));
  const keyHits = c.keyEvidenceIds.filter((id) => s.discoveredClues.includes(id));

  if (accused === c.culpritId && keyHits.length >= 2) {
    const rank: Verdict['rank'] =
      motiveMatched && keyHits.length >= 3 && s.contradictions.length >= 1
        ? 'S'
        : motiveMatched || keyHits.length >= 3
          ? 'A'
          : 'B';
    s.solved = true;
    s.rank = rank;
    const verdict: Verdict = { solved: true, rank, accused, culprit: c.culpritName, motiveMatched, keyEvidenceCount: keyHits.length };
    s.lastVerdict = verdict;
    const reply = `Warrant signed! Rank ${rank} detective work. You nailed ${c.culpritName} with ${keyHits.length} corroborating clues${motiveMatched ? ' and an airtight motive. ' : '. '}${c.closingConfession}`;
    pushLine(s, 'npc', 'Captain Holloway', reply, 'case_solved');
    pushWire(s, 'out', 'relay', { type: 'text', token: reply, last: true });
    return { state: s, speakerExt: '9', speakerName: 'Captain Holloway', voiceId: HOLLOWAY_VOICE, text: reply, eventKind: 'case_solved', unlockedClues: [], patchTone: 'siren', verdict };
  }

  if (accused === c.culpritId) {
    const verdict: Verdict = { solved: false, rank: 'INCOMPLETE', accused, motiveMatched, keyEvidenceCount: keyHits.length };
    s.lastVerdict = verdict;
    const reply = `Right suspect (${c.culpritName}), but only ${keyHits.length} key clue logged! Gather at least 2 key clues first.`;
    pushLine(s, 'npc', 'Captain Holloway', reply, 'insufficient_evidence');
    return { state: s, speakerExt: '9', speakerName: 'Captain Holloway', voiceId: HOLLOWAY_VOICE, text: reply, eventKind: 'insufficient_evidence', unlockedClues: [], patchTone: null, verdict };
  }

  const verdict: Verdict = { solved: false, rank: 'F', accused, motiveMatched, keyEvidenceCount: keyHits.length };
  s.lastVerdict = verdict;
  const reply = `Hold it — ${accused.toUpperCase()}'s lawyer will laugh that warrant out of night court! Dial 0 to re-check Mabel's logs.`;
  pushLine(s, 'npc', 'Captain Holloway', reply, 'wrong_accusation');
  return { state: s, speakerExt: '9', speakerName: 'Captain Holloway', voiceId: HOLLOWAY_VOICE, text: reply, eventKind: 'wrong_accusation', unlockedClues: [], patchTone: null, verdict };
}

export function buildTwimlPreview(mode: 'relay' | 'stream', caseId: string, baseUrl: string): string {
  const clean = (baseUrl.trim() || 'https://your-service.onrender.com').replace(/\/+$/, '');
  const wsBase = clean.replace(/^https:\/\//, 'wss://').replace(/^http:\/\//, 'ws://');
  if (mode === 'stream') {
    return `<?xml version="1.0" encoding="UTF-8"?>\n<Response>\n  <Say voice="Polly.Joanna-Neural">Connecting you to Meridian Switchboard, Exchange Klondike Five.</Say>\n  <Connect>\n    <Stream name="switchboard-1947-audio" url="${wsBase}/ws/media?case=${caseId}">\n      <Parameter name="caseId" value="${caseId}" />\n      <Parameter name="exchange" value="KLondike-5" />\n    </Stream>\n  </Connect>\n</Response>`;
  }
  return `<?xml version="1.0" encoding="UTF-8"?>\n<Response>\n  <Connect action="${clean}/twiml/status">\n    <ConversationRelay\n      url="${wsBase}/ws/relay?case=${caseId}"\n      ttsProvider="Amazon"\n      voice="Polly.Joanna-Neural"\n      language="en-US"\n      transcriptionProvider="Deepgram"\n      dtmfDetection="true"\n      interruptible="true">\n      <Parameter name="caseId" value="${caseId}" />\n      <Parameter name="exchange" value="KLondike-5" />\n    </ConversationRelay>\n  </Connect>\n</Response>`;
}
