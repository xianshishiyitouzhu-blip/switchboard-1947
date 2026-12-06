# Switchboard 1947

**An interactive film-noir rotary-phone detective mystery powered by Twilio ConversationRelay & Media Streams (`G.711 μ-law 8 kHz`).**

Built for **Twilio Voice AI Hackathon — Track 2: The Voice-First NPC**.

> Dial into the Meridian Hotel switchboard (`Exchange KLondike-5`) on a rainy 1947 Tuesday night. Patch across 4 memory-sharing NPCs using live DTMF keypad extensions (`0`, `4`, `6`, `8`, `9`), **cut nervous suspects off mid-sentence (`barge-in`) to rattle secret slip-ups**, catch cross-room alibi contradictions, hang up and call back with persistent SQLite memory, and nail the culprit with Captain Holloway across **3 replayable mystery cases**.

- **Interactive Browser Switchboard (Live Demo):** `https://xianshishiyitouzhu-blip.github.io/switchboard-1947/`
- **Backend Runtime:** Pure Python 3.10–3.14+ (**zero mandatory pip dependencies** — `asyncio`, `sqlite3`, `hmac`, pure-Python RFC-6455 WebSocket & ITU-T G.711 μ-law codec)
- **License:** MIT

---

## Signature Voice-First NPC Mechanics

| Mechanic | How Twilio Powers It | Gameplay Impact |
|---|---|---|
| **Live Extension Patching** | DTMF `0 / 4 / 6 / 8 / 9` events (or spoken `"connect Clara"`) | Seamlessly swaps active character persona, emotional vector, TTS voice profile & patch chime inside a single phone call |
| **Barge-In Interrogation Psychology** | Real-time `interrupt` (`utteranceUntilInterrupt`) on ConversationRelay & VAD-triggered `clear` on Media Streams | Rewrites NPC memory to the exact spoken prefix and triggers **divergent character reactions**: cutting off `rattles` suspects (Victor) shatters composure and drops hidden clues; cutting off `hardens` counsel (Clara) costs `-14` trust! |
| **Cross-Room Alibi Contradictions** | Shared session dossier across all 4 extensions | Bring Mabel's `23:18` elevator jam from Ext. `0` to Clara on Ext. `6` to crack her alibi and draw a crimson string on the evidence corkboard |
| **Secret Rotary Knock (`*9`)** | Multi-digit buffered DTMF star codes (`*9`, `*0`, `#`) | Unlocks reluctant night bellman Arthur Bell (Ext. `8`) — or earn his `trust >= 60` via polite, empathetic phrasing |
| **Persistent Call-Back Memory** | Salted HMAC-SHA256 `From` pseudonym + SQLite | Hang up and redial later: Mabel greets you as a returning detective with your pinned clues & NPC moods intact — **zero raw phone numbers stored on disk** |
| **3 Replayable Mysteries** | `?case=case-408 \| case-velvet \| case-boiler` | Three distinct culprits (`Clara Sterling`, `Victor Crane`, `Arthur Bell`), motives, evidence graphs, and `S / A / B / F` warrant grading |

---

## Architecture

```mermaid
flowchart LR
    Caller["PSTN Caller / Browser Mic"] --> Twilio["Twilio Programmable Voice"]
    Twilio -->|"POST /twiml/voice\n(X-Twilio-Signature HMAC-SHA1)"| Server["Python asyncio Server\nsrc/switchboard/server.py"]
    Twilio <-->|"WSS /ws/relay\nConversationRelay JSON\n(setup, prompt, interrupt, dtmf)"| WS["Pure-Python RFC-6455\nsrc/switchboard/ws.py"]
    Twilio <-->|"WSS /ws/media\nMedia Streams 8kHz PCMU\n(media, mark, clear, dtmf)"| MuLaw["G.711 mu-law Codec & VAD\nsrc/switchboard/mulaw.py"]
    WS --> Engine["Noir Interrogation Engine\nsrc/switchboard/engine.py"]
    MuLaw --> Engine
    Engine --> Cases["3 Mystery Case Graphs\nsrc/switchboard/cases.py"]
    Engine --> Memory["SQLite Dossier Store\n(Salted SHA-256 Caller Hash)"]
    Engine -.->|"Optional persona polish"| LLM["OpenAI / Anthropic / Gemini\n(Deterministic zero-key default)"]
    Web["React 18 + Vite Switchboard UI\n(Red-String SVG Corkboard + Wire Log)"] <-->|"Standalone OR REST /api/*"| Server
```

---

## Cast & Barge-In Archetypes

| Ext | Character | Room | Twilio Voice Profile | Barge-In Archetype |
|---|---|---|---|---|
| `0` | **Mabel Vance** — Night Switchboard Operator | Lobby Cord-Board | `Polly.Joanna-Neural` | `steady` (calm under interruption) |
| `4` | **Victor Crane** — Lounge Jazz Pianist | Room 404 | `Polly.Matthew-Neural` | `rattles` (`-18` composure; drops slip-up clue at `<= 35`) |
| `6` | **Clara Sterling** — Estate Attorney | Room 406 | `Polly.Amy-Neural` | `hardens` (`-14` trust, `+10` suspicion) |
| `8` | **Arthur Bell** — Night Bellman | Service Desk 408-B | `Polly.Brian-Neural` | `flustered` (opens up via `*9` rotary knock or `trust >= 60`) |
| `9` | **Captain Holloway** — Homicide Desk | Precinct Direct | `Polly.Gregory-Neural` | Accusation desk (`S / A / B / F` ranking) |

*(Dial `#` on any extension for a whispered dossier recap from Mabel, or `*0` to replay the current room's greeting.)*

---

## Repository Layout

```text
switchboard-1947/
├── .github/workflows/
│   ├── ci.yml                  # Python 3.11/3.12/3.13 + Node 22 CI
│   └── pages.yml               # GitHub Pages auto-deploy for web/dist/
├── src/switchboard/
│   ├── mulaw.py                # Pure-Python ITU-T G.711 mu-law codec, dual-tone synth & VAD
│   ├── twilio_sig.py           # X-Twilio-Signature HMAC-SHA1 validator, TwiML & REST caller
│   ├── cases.py                # 3 full replayable 1947 mystery cases
│   ├── memory.py               # Salted-SHA-256 SQLite cross-call persistence
│   ├── engine.py               # Interrogation, DTMF patching, barge-in psychology & grading
│   ├── llm.py                  # Optional OpenAI / Anthropic / Gemini adapter + voice chunker
│   ├── ws.py                   # Pure-Python RFC-6455 WebSocket handshake & frame codec
│   └── server.py               # Asyncio HTTP + dual-transport WS server + static hardening
├── scripts/
│   └── simulate_call.py        # End-to-end live loopback demo (Relay Rank S + Media VAD)
├── tests/
│   └── test_switchboard.py     # 17 unit & live HTTP/WS loopback integration tests
├── web/                        # React 18 + Vite + TypeScript interactive noir switchboard
├── Dockerfile                  # Multi-stage Node 22 + Python 3.12-slim container
├── render.yaml                 # 1-click Render free-tier WSS deploy blueprint
├── .env.example                # Documented environment variables
└── LICENSE                     # MIT
```

---

## Quick Start (Zero API Keys Required)

### 1. Run Python Unit Tests & Live Dual-Transport Loopback Simulation

```bash
# Python 3.10–3.14+ (zero pip install required)
python -m unittest discover -s tests -v
python scripts/simulate_call.py
```

`simulate_call.py` boots a real local server on an ephemeral port and runs:
- A complete **Rank S** call over `/ws/relay` (`setup` -> split `prompt` buffering -> `dtmf 4` -> barge-in `interrupt` slip-up -> `dtmf 6` alibi contradiction -> `dtmf 8` + `*9` rotary knock -> `dtmf 9` arrest -> returning callback `#2`).
- A live **8 kHz G.711 μ-law** audio call over `/ws/media` (4 × 20ms ringback `media` frames + `mark=ringback_done` + synthesized speech burst triggering VAD `clear`).

### 2. Build & Run the Interactive Web Switchboard

```bash
cd web
npm install
npm run typecheck
npm test
npm run build
npm run dev
```

Or serve both the Twilio backend and built UI together from Python:

```bash
PYTHONPATH=src python -m switchboard.server
# Opens http://localhost:8047
```

---

## Connecting to a Live Twilio Phone Number

1. Deploy `switchboard-1947` using `render.yaml` (or Docker / `ngrok http 8047`) to obtain a public HTTPS/WSS URL (`PUBLIC_BASE_URL`).
2. Copy `.env.example` to `.env` and configure:
   - `PUBLIC_BASE_URL=https://<your-host>`
   - `CALLER_HASH_SALT=<random-32-byte-secret>`
   - `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_PHONE_NUMBER`
   - Optional: `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, or `GEMINI_API_KEY` (leave blank for deterministic noir engine).
3. In the **Twilio Console → Phone Numbers → Voice Configuration**, set *"A call comes in"* webhook (`HTTP POST`) to:
   - **ConversationRelay mode (recommended):** `https://<your-host>/twiml/voice?case=case-408`
   - **Media Streams mode (works on free trial accounts too!):** `https://<your-host>/twiml/voice?mode=stream&case=case-408`
4. Optionally switch cases by changing `case=case-velvet` or `case=case-boiler`, or trigger outbound calls via `POST /api/call/outbound` (`{"to":"+14155550199","case_id":"case-408","mode":"relay"}`).

---

## Security & Reliability Highlights

- **Twilio Signature Verification**: Constant-time `hmac.compare_digest` `X-Twilio-Signature` validation verified against both canonical Twilio HMAC-SHA1 docs vectors (`RSOYDt4T1cUTdK1PDd93/VVr8B8=` and `0/KCTR6DLpKmkAf8muzZqo1nDgQ=`).
- **Privacy-Preserving Persistence**: Raw caller phone numbers are hashed with salted HMAC-SHA256 before hitting SQLite (verified by binary scan in `test_switchboard.py`).
- **RFC-6455 Hardening**: Verified §1.3 accept-key vector, enforces client masking (`1002` close on unmasked frames), caps frame/message size at `256 KB` (`1009` close).
- **HTTP Hardening**: `os.path.commonpath` static traversal guard (`403` on `..` / `%2e%2e` / `\`), `X-Content-Type-Options: nosniff`, `64 KB` request body cap (`413`), strict XML escaping in all TwiML builders.

---

## License

MIT — see [LICENSE](./LICENSE).
