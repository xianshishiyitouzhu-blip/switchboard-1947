"""Replayable 1947 film-noir mystery case definitions for Switchboard 1947.

Three distinct cases share the Meridian Hotel switchboard cast (4 memory-sharing
NPCs + Captain Holloway's accusation desk) with different culprits, motives,
evidence graphs, barge-in slip-ups, and cross-character contradiction rules.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ClueDef:
    id: str
    title: str
    source_ext: str
    summary: str
    keywords: tuple[str, ...]
    unlock_method: str  # "question" | "barge_in" | "contradiction" | "secret_knock"
    contradicts_ext: str | None = None
    requires_clue: str | None = None
    min_trust: int = 0


@dataclass(frozen=True)
class CharacterDef:
    ext: str
    id: str
    name: str
    role: str
    room: str
    voice_id: str
    barge_in_style: str  # "steady" | "rattles" | "hardens" | "flustered"
    base_trust: int
    base_suspicion: int
    base_composure: int
    greeting: str
    returning_greeting: str
    alibi_statement: str
    barge_in_response: str
    barge_in_slip_clue: str | None
    barge_in_slip_line: str
    contradiction_clue_in: str | None
    contradiction_clue_out: str | None
    contradiction_line: str
    secret_knock_clue: str | None
    secret_knock_line: str
    topic_lines: dict[str, str] = field(default_factory=dict)
    fallback_lines: tuple[str, ...] = ()


@dataclass(frozen=True)
class CaseDef:
    id: str
    title: str
    subtitle: str
    year: int
    exchange: str
    victim_or_target: str
    culprit_id: str
    culprit_name: str
    motive_keywords: tuple[str, ...]
    motive_label: str
    key_evidence_ids: tuple[str, ...]
    briefing: str
    closing_confession: str
    characters: dict[str, CharacterDef]
    clues: dict[str, ClueDef]


def _build_case_408() -> CaseDef:
    clues = {
        "elevator_log": ClueDef(
            id="elevator_log",
            title="Jammed Elevator Log (23:18)",
            source_ext="0",
            summary="Mabel's board logged the brass cage stuck between floors 3 and 4 from 23:18 to 23:29.",
            keywords=("elevator", "log", "switchboard", "jam", "23:18", "time", "call"),
            unlock_method="question",
            contradicts_ext="6",
        ),
        "toll_slip": ClueDef(
            id="toll_slip",
            title="Long-Distance Toll Slip",
            source_ext="0",
            summary="Room 406 placed a rush call to a notary desk at 23:05 asking about invalidating a witness signature.",
            keywords=("toll", "notary", "406", "clara", "slip", "trunk", "long distance"),
            unlock_method="question",
            contradicts_ext="6",
        ),
        "torn_sheet": ClueDef(
            id="torn_sheet",
            title="Torn Nocturne Sheet Music",
            source_ext="4",
            summary="Victor claims he never left Room 404, yet his sleeve tore a page caught outside 408's transom.",
            keywords=("piano", "music", "sheet", "alibi", "playing", "song", "404"),
            unlock_method="question",
        ),
        "victor_slip": ClueDef(
            id="victor_slip",
            title="Perfume in the Corridor (Barge-In Slip)",
            source_ext="4",
            summary="Rattled mid-sentence, Victor blurted that he smelled jasmine perfume rushing down the service stair at 23:21.",
            keywords=("jasmine", "perfume", "stair", "corridor", "woman", "saw"),
            unlock_method="barge_in",
            contradicts_ext="6",
        ),
        "wax_seal": ClueDef(
            id="wax_seal",
            title="Melted Burgundy Wax Seal",
            source_ext="6",
            summary="Clara admits drafting the Meridian estate codicil earlier that evening, sealed in burgundy wax.",
            keywords=("will", "codicil", "estate", "wax", "seal", "document", "alibi"),
            unlock_method="question",
        ),
        "cracked_alibi": ClueDef(
            id="cracked_alibi",
            title="Cracked Elevator Alibi",
            source_ext="6",
            summary="Confronted with the 23:18 elevator jam, Clara slipped: she took the stairs to 408 carrying the unsigned codicil.",
            keywords=("elevator", "23:18", "jam", "notary", "jasmine", "perfume", "stairs"),
            unlock_method="contradiction",
            requires_clue="elevator_log",
        ),
        "master_pass": ClueDef(
            id="master_pass",
            title="Signed Service-Stair Pass (Ext *9)",
            source_ext="8",
            summary="Arthur quietly slipped over the linen-room pass: Clara borrowed the 408 duplicate key at 23:16 promising fifty dollars.",
            keywords=("key", "pass", "duplicate", "door", "knock", "linen", "who"),
            unlock_method="secret_knock",
        ),
    }

    characters = {
        "0": CharacterDef(
            ext="0",
            id="mabel",
            name="Mabel Vance",
            role="Night Switchboard Operator",
            room="Lobby Cord-Board",
            voice_id="Polly.Joanna-Neural",
            barge_in_style="steady",
            base_trust=58,
            base_suspicion=10,
            base_composure=88,
            greeting=(
                "Meridian Switchboard, Klondike Five. Rainy Tuesday, eleven-forty-two. "
                "Look, Mac — Arthur says old man Meridian in Room 408 went quiet after the elevator jammed. "
                "Ask me about the call log, or press 4 for Victor Crane, 6 for Clara Sterling, 8 for Arthur Bell, "
                "or 9 when you're ready to phone Captain Holloway."
            ),
            returning_greeting=(
                "Back on my line, detective? Rain's still hammering the awning, and nobody's checked out yet. "
                "I kept your dossier slips clipped beside the pegboard. Press 4, 6, 8, or 9 — or press pound for a recap."
            ),
            alibi_statement="I don't leave this stool between ten and six. Plugs don't patch themselves.",
            barge_in_response="Easy with the wire, sweetheart — cut me off all you like, the pegboard still remembers.",
            barge_in_slip_clue=None,
            barge_in_slip_line="",
            contradiction_clue_in=None,
            contradiction_clue_out=None,
            contradiction_line="",
            secret_knock_clue=None,
            secret_knock_line="",
            topic_lines={
                "elevator_log": (
                    "Check the brass board: the elevator jammed between three and four at 23:18 sharp, "
                    "didn't budge until 23:29. Anyone claiming they rode the lift at twenty past is selling fog."
                ),
                "toll_slip": (
                    "Funny you ask about the trunk lines. At 23:05, Room 406 — Sterling, the estate lawyer — "
                    "put through a rush toll call to a county notary asking what voids a witness signature."
                ),
            },
            fallback_lines=(
                "Try asking about the elevator log or the Room 406 toll slip. Or tap 4, 6, or 8 to patch straight through.",
                "Arthur over on extension 8 gets jittery around detectives. If he clams up, try dialing star-nine — our old night-shift knock.",
            ),
        ),
        "4": CharacterDef(
            ext="4",
            id="victor",
            name="Victor Crane",
            role="Lounge Jazz Pianist",
            room="Room 404",
            voice_id="Polly.Matthew-Neural",
            barge_in_style="rattles",
            base_trust=44,
            base_suspicion=42,
            base_composure=45,
            greeting=(
                "Yeah? Room 404 — Crane speaking. If this is the desk about the upright piano, "
                "I was rehearsing a slow nocturne past eleven. Wait — who put you on the house wire?"
            ),
            returning_greeting=(
                "You again? Look, my hands are shaking enough already — I told you I don't know what happened inside 408."
            ),
            alibi_statement=(
                "I stayed right at these keys from eleven straight through midnight, running arpeggios, "
                "never stepped a shoe past my own threshold, swear on my Steinway—"
            ),
            barge_in_response=(
                "Whoa—hey, stop cutting across me! I'm trying to think—you make me sound guilty just breathing on the line!"
            ),
            barge_in_slip_clue="victor_slip",
            barge_in_slip_line=(
                "Alright, alright, quit barking over me! I opened my door at 23:21 for a smoke—fine! "
                "I didn't touch 408, I just caught heavy jasmine perfume flying past the service stair door. "
                "Same perfume Sterling wears in the lounge!"
            ),
            contradiction_clue_in=None,
            contradiction_clue_out=None,
            contradiction_line="",
            secret_knock_clue=None,
            secret_knock_line="",
            topic_lines={
                "torn_sheet": (
                    "Alright, maybe I paced the hall once holding my nocturne chart—my cuff snagged a corner near 408's door. "
                    "Wait... I shouldn't talk so fast. Ask me my alibi again if you doubt my tempo."
                ),
            },
            fallback_lines=(
                "I'm just a piano player nursing a flat gin. Ask about the music sheet or my alibi—and don't rush my cadence.",
                "Room 406 had lights burning under the door all night. Clara wears the loudest jasmine in Chicago.",
            ),
        ),
        "6": CharacterDef(
            ext="6",
            id="clara",
            name="Clara Sterling",
            role="Estate Attorney",
            room="Room 406",
            voice_id="Polly.Amy-Neural",
            barge_in_style="hardens",
            base_trust=38,
            base_suspicion=55,
            base_composure=82,
            greeting=(
                "Sterling. Room 406. It is nearly midnight, so unless you carry a warrant signed in ink, "
                "state your business cleanly and keep your voice off mine."
            ),
            returning_greeting=(
                "Back again? I trust you brought actual evidence this time rather than hotel gossip."
            ),
            alibi_statement=(
                "I rode the elevator straight down to the lobby mezzanine at 23:20 to fetch my briefcase "
                "and returned at 23:27. Everything was sealed in burgundy wax before ten."
            ),
            barge_in_response=(
                "Do not interrupt counsel mid-sentence. That tone just cost you whatever goodwill you had left."
            ),
            barge_in_slip_clue=None,
            barge_in_slip_line="",
            contradiction_clue_in="elevator_log",
            contradiction_clue_out="cracked_alibi",
            contradiction_line=(
                "...Quiet for a second. Fine — Mabel's brass box caught the jam at 23:18, did it? "
                "So I misremembered the lift. I used the back stair to step past 408 with the unsigned codicil — "
                "Meridian threatened to cut my firm's entire inheritance retainer tonight, not that you can prove I entered!"
            ),
            secret_knock_clue=None,
            secret_knock_line="",
            topic_lines={
                "wax_seal": (
                    "Yes, I drafted the estate codicil and sealed the envelope in burgundy wax at ten. "
                    "At 23:20 I rode the elevator down to the lobby for fresh stationery. Completely routine."
                ),
            },
            fallback_lines=(
                "Check your facts before calling Room 406. My elevator ride at 23:20 is clean unless you have proof otherwise.",
                "As Mr. Meridian's attorney, I advise you to press 0 and let Mabel close the line.",
            ),
        ),
        "8": CharacterDef(
            ext="8",
            id="arthur",
            name="Arthur Bell",
            role="Night Bellman",
            room="Service Desk 408-B",
            voice_id="Polly.Brian-Neural",
            barge_in_style="flustered",
            base_trust=45,
            base_suspicion=25,
            base_composure=52,
            greeting=(
                "S-service desk, bellman Arthur speaking. Keep it low, sir — the corridor echoes like a church. "
                "I can't lose this job over rich folks' secrets."
            ),
            returning_greeting=(
                "Is that still you on the line, detective? Remember, I never saw nothing unless I know I can trust you."
            ),
            alibi_statement="I was folding towels behind the linen cage all quarter-hour, sir, honest.",
            barge_in_response="S-sorry sir! Please don't shout down the receiver, my nerves are shot.",
            barge_in_slip_clue=None,
            barge_in_slip_line="",
            contradiction_clue_in=None,
            contradiction_clue_out=None,
            contradiction_line="",
            secret_knock_clue="master_pass",
            secret_knock_line=(
                "Wait — star-nine... Mabel gave you the night-shift knock! Alright, listen close: "
                "at 23:16 Miss Sterling slipped me a crisp fifty and borrowed the Room 408 duplicate passkey from the linen board. "
                "She signed the slip in trembling ink before heading up the service stair!"
            ),
            topic_lines={
                "master_pass": (
                    "I... I promised I wouldn't say who borrowed the duplicate key from the linen room. "
                    "Dial Mabel's night-shift knock — star-nine — or give me your word you'll keep me safe."
                ),
            },
            fallback_lines=(
                "Please, sir, ask nicely and keep me protected — or ask Mabel on zero how the night crew knocks on this line.",
                "Someone paid fifty dollars for the linen passkey right before the elevator froze.",
            ),
        ),
    }

    return CaseDef(
        id="case-408",
        title="The Room 408 Codicil",
        subtitle="A jammed brass elevator, a vanished inheritance, and jasmine on the back stair.",
        year=1947,
        exchange="KLondike-5",
        victim_or_target="Elias Meridian's signed estate codicil (Room 408)",
        culprit_id="clara",
        culprit_name="Clara Sterling",
        motive_keywords=("inheritance", "codicil", "will", "estate", "retainer", "money", "firm"),
        motive_label="Protecting her firm's inheritance retainer by swapping the unsigned codicil",
        key_evidence_ids=("elevator_log", "cracked_alibi", "master_pass", "victor_slip", "toll_slip"),
        briefing=(
            "At 23:18 the Meridian Hotel elevator jammed between floors 3 and 4. "
            "Moments later, Room 408's safe was opened and the estate codicil vanished."
        ),
        closing_confession=(
            "Clara drops the receiver onto the mahogany desk with a hollow clack. "
            "'Twelve years cleaning up Meridian's messes, and he wanted to sign it all away at midnight...' "
            "Squad car sirens bloom across the wet asphalt outside."
        ),
        characters=characters,
        clues=clues,
    )


def _build_case_velvet() -> CaseDef:
    clues = {
        "pawn_call": ClueDef(
            id="pawn_call",
            title="Bookie Trunk Call (22:48)",
            source_ext="0",
            summary="Room 404 rang a South Side bookie at 22:48 begging for an extension until midnight.",
            keywords=("bookie", "call", "log", "404", "debt", "gambling", "victor"),
            unlock_method="question",
            contradicts_ext="4",
        ),
        "stage_key": ClueDef(
            id="stage_key",
            title="Bandstand Latch Scratch",
            source_ext="0",
            summary="House security noted rosin dust and fresh brass scratches on the Velvet Room cabinet.",
            keywords=("cabinet", "latch", "stage", "rosin", "bandstand", "saxophone"),
            unlock_method="question",
        ),
        "piano_case": ClueDef(
            id="piano_case",
            title="Oversized Gladwell Trunk",
            source_ext="4",
            summary="Victor admits hauling an extra leather case out of the Velvet Room right after the last set.",
            keywords=("case", "trunk", "alibi", "set", "velvet", "sax", "saxophone"),
            unlock_method="question",
        ),
        "victor_bookie_slip": ClueDef(
            id="victor_bookie_slip",
            title="Gambling Marker Slip (Barge-In)",
            source_ext="4",
            summary="Interrupted mid-excuse, Victor blurted out he owed Sal four thousand dollars by sunrise!",
            keywords=("owe", "sal", "debt", "marker", "gambling"),
            unlock_method="barge_in",
        ),
        "victor_cracked": ClueDef(
            id="victor_cracked",
            title="Pawned Gold Selmer Serial",
            source_ext="4",
            summary="Confronted with the 22:48 bookie log, Victor admitted stashing the gold Selmer inside the coat check.",
            keywords=("bookie", "22:48", "debt", "404", "gambling", "log"),
            unlock_method="contradiction",
            requires_clue="pawn_call",
        ),
        "insurance_rider": ClueDef(
            id="insurance_rider",
            title="Unsigned Lloyd's Rider",
            source_ext="6",
            summary="Clara confirms the club owner refused to insure the saxophone — ruling out insurance fraud.",
            keywords=("insurance", "policy", "club", "owner", "alibi", "rider"),
            unlock_method="question",
        ),
        "coat_ticket": ClueDef(
            id="coat_ticket",
            title="Coat-Check Stub #77 (Ext *9)",
            source_ext="8",
            summary="Arthur kept the duplicate stub: Victor checked a heavy velvet-lined horn case under a fake name at 23:12.",
            keywords=("ticket", "stub", "coat", "check", "case", "who"),
            unlock_method="secret_knock",
        ),
    }

    characters = {
        "0": CharacterDef(
            ext="0",
            id="mabel",
            name="Mabel Vance",
            role="Night Switchboard Operator",
            room="Lobby Cord-Board",
            voice_id="Polly.Joanna-Neural",
            barge_in_style="steady",
            base_trust=60,
            base_suspicion=8,
            base_composure=90,
            greeting=(
                "Meridian Switchboard. Big trouble downstairs — the gold Selmer saxophone vanished from the Velvet Lounge right before the encore! "
                "Ask about my call log or the bandstand latch, or press 4 for Victor, 6 for Clara, 8 for Arthur, 9 for Holloway."
            ),
            returning_greeting="Still chasing that gold horn, detective? Press 4, 6, 8, or 9 — my pegboard's hot.",
            alibi_statement="Busy patching jazz fans to taxis all evening.",
            barge_in_response="Hold your horses, Mac — I talk fast enough without static.",
            barge_in_slip_clue=None,
            barge_in_slip_line="",
            contradiction_clue_in=None,
            contradiction_clue_out=None,
            contradiction_line="",
            secret_knock_clue=None,
            secret_knock_line="",
            topic_lines={
                "pawn_call": "At 22:48 Room 404 — Victor Crane — rang a South Side bookie begging for until midnight to cover a gambling debt.",
                "stage_key": "Stage guard saw fresh brass scratches and violin rosin right along the Velvet Lounge cabinet lock.",
            },
            fallback_lines=("Try asking about the Room 404 bookie call or the bandstand cabinet.",),
        ),
        "4": CharacterDef(
            ext="4",
            id="victor",
            name="Victor Crane",
            role="Lounge Jazz Pianist",
            room="Room 404",
            voice_id="Polly.Matthew-Neural",
            barge_in_style="rattles",
            base_trust=40,
            base_suspicion=55,
            base_composure=38,
            greeting="Room 404! Look, losing a Selmer breaks my heart too, alright? Don't pin the lounge lock on the piano guy.",
            returning_greeting="Why do you keep ringing 404? I've got a midnight train to think about—uh, a late set!",
            alibi_statement="My pockets are clean, I've got zero debts, zero calls out tonight, just tuning charts inside my trunk—",
            barge_in_response="Hey—wait—quit slamming over my sentence!",
            barge_in_slip_clue="victor_bookie_slip",
            barge_in_slip_line="Fine! Quit yelling—yes, I owe Sal four grand on the tracks by sunrise, alright?! Doesn't mean I fenced the horn!",
            contradiction_clue_in="pawn_call",
            contradiction_clue_out="victor_cracked",
            contradiction_line=(
                "Mabel logged that 22:48 call? ...Lord, I'm cooked. I hid the gold Selmer in the coat check to buy one night with Sal. "
                "I swear I was gonna buy it back after Saturday's gig!"
            ),
            secret_knock_clue=None,
            secret_knock_line="",
            topic_lines={
                "piano_case": "That oversized leather trunk? Just metronomes and spare sheet charts. Totally empty before the encore.",
            },
            fallback_lines=("Ask about my trunk or my alibi — and stop breathing down the receiver.",),
        ),
        "6": CharacterDef(
            ext="6",
            id="clara",
            name="Clara Sterling",
            role="Estate Attorney",
            room="Room 406",
            voice_id="Polly.Amy-Neural",
            barge_in_style="hardens",
            base_trust=46,
            base_suspicion=20,
            base_composure=86,
            greeting="Sterling, 406. I heard the brass section was robbed. If you suspect insurance fraud, check the paperwork first.",
            returning_greeting="Still auditing the lounge heist?",
            alibi_statement="Reviewing club riders at my desk since ten.",
            barge_in_response="Interrupt me once more and I disconnect.",
            barge_in_slip_clue=None,
            barge_in_slip_line="",
            contradiction_clue_in=None,
            contradiction_clue_out=None,
            contradiction_line="",
            secret_knock_clue=None,
            secret_knock_line="",
            topic_lines={
                "insurance_rider": "The Lloyd's rider was never signed — the hotel receives zero payout on that saxophone. Look for someone desperate for cash tonight.",
            },
            fallback_lines=("Ask about the insurance rider. Otherwise ring extension 4.",),
        ),
        "8": CharacterDef(
            ext="8",
            id="arthur",
            name="Arthur Bell",
            role="Night Bellman",
            room="Service Desk 408-B",
            voice_id="Polly.Brian-Neural",
            barge_in_style="flustered",
            base_trust=48,
            base_suspicion=18,
            base_composure=54,
            greeting="Bell desk! Oh, sir, Victor looked pale as chalk coming past the coat room...",
            returning_greeting="Still holding the coat log safe, detective.",
            alibi_statement="Sorting hat checks at the foyer stand.",
            barge_in_response="Oh! Sorry sir, you startled me!",
            barge_in_slip_clue=None,
            barge_in_slip_line="",
            contradiction_clue_in=None,
            contradiction_clue_out=None,
            contradiction_line="",
            secret_knock_clue="coat_ticket",
            secret_knock_line="Star-nine! Okay—stub #77! Victor Crane checked a heavy velvet-lined horn case under 'Mr. Blue' at 23:12 sharp!",
            topic_lines={
                "coat_ticket": "I can't hand over a guest's coat-check stub without Mabel's star-nine night knock!",
            },
            fallback_lines=("Try star-nine on the keypad if Mabel cleared you, sir.",),
        ),
    }

    return CaseDef(
        id="case-velvet",
        title="The Velvet Saxophone Heist",
        subtitle="A missing gold Selmer, a midnight bookie deadline, and coat-check stub #77.",
        year=1947,
        exchange="KLondike-5",
        victim_or_target="Custom 1939 Gold Selmer Balanced Action Saxophone",
        culprit_id="victor",
        culprit_name="Victor Crane",
        motive_keywords=("gambling", "debt", "bookie", "sal", "money", "tracks", "marker"),
        motive_label="Paying off a $4,000 gambling debt to a South Side bookie by sunrise",
        key_evidence_ids=("pawn_call", "victor_cracked", "victor_bookie_slip", "coat_ticket"),
        briefing="During intermission at the Velvet Lounge, the headliner's custom gold Selmer saxophone disappeared.",
        closing_confession="Victor slumps over the upright keys, playing one mournful minor chord before surrendering stub #77.",
        characters=characters,
        clues=clues,
    )


def _build_case_boiler() -> CaseDef:
    clues = {
        "fuse_trip": ClueDef(
            id="fuse_trip",
            title="Sub-Basement Trunk Drop (23:09)",
            source_ext="0",
            summary="Only the service-desk breaker box can drop trunk line #3 without tripping the lobby lamps.",
            keywords=("breaker", "fuse", "line", "boiler", "log", "23:09", "blackout"),
            unlock_method="question",
            contradicts_ext="8",
        ),
        "photo_negatives": ClueDef(
            id="photo_negatives",
            title="Missing Safe-Deposit Negatives",
            source_ext="6",
            summary="Clara reports blackmail photographs stored for a senator vanished from the vault during the 23:09 blackout.",
            keywords=("photo", "negatives", "blackmail", "vault", "senator", "missing"),
            unlock_method="question",
        ),
        "soot_cuff": ClueDef(
            id="soot_cuff",
            title="Coal Soot on White Gloves",
            source_ext="4",
            summary="Victor saw Arthur brushing fresh boiler coal soot off his bellman gloves outside the darkroom at 23:14.",
            keywords=("gloves", "soot", "coal", "arthur", "bellman", "saw"),
            unlock_method="question",
            contradicts_ext="8",
        ),
        "arthur_slip": ClueDef(
            id="arthur_slip",
            title="Boiler Key Slip (Barge-In)",
            source_ext="8",
            summary="Startled mid-sentence, Arthur admitted keeping an unregistered copy of the basement darkroom key!",
            keywords=("basement", "key", "darkroom", "boiler"),
            unlock_method="barge_in",
        ),
        "arthur_cracked": ClueDef(
            id="arthur_cracked",
            title="Confessed Breaker Sabotage",
            source_ext="8",
            summary="Confronted with the 23:09 service-desk breaker log, Arthur broke down: he pulled trunk #3 to burn his brother's blackmail negatives.",
            keywords=("breaker", "fuse", "23:09", "soot", "gloves", "coal", "trunk"),
            unlock_method="contradiction",
            requires_clue="fuse_trip",
        ),
        "ash_envelope": ClueDef(
            id="ash_envelope",
            title="Charred Manila Envelope (Ext *9)",
            source_ext="8",
            summary="Arthur quietly confessed where he hid the remaining negatives behind boiler gauge #4.",
            keywords=("ash", "envelope", "gauge", "brother"),
            unlock_method="secret_knock",
        ),
    }

    characters = {
        "0": CharacterDef(
            ext="0",
            id="mabel",
            name="Mabel Vance",
            role="Night Switchboard Operator",
            room="Lobby Cord-Board",
            voice_id="Polly.Joanna-Neural",
            barge_in_style="steady",
            base_trust=58,
            base_suspicion=10,
            base_composure=88,
            greeting=(
                "Meridian Switchboard. Trunk line three blinked dead at 23:09 sharp — somebody killed the sub-basement vault alarm! "
                "Ask about the breaker log, or press 4 for Victor, 6 for Clara, 8 for Arthur, 9 for Holloway."
            ),
            returning_greeting="Boiler's still hissing downstairs, detective. Press 4, 6, 8, or 9.",
            alibi_statement="Watching every lamp on the pegboard when #3 dropped.",
            barge_in_response="Save the static for the breaker room, Mac.",
            barge_in_slip_clue=None,
            barge_in_slip_line="",
            contradiction_clue_in=None,
            contradiction_clue_out=None,
            contradiction_line="",
            secret_knock_clue=None,
            secret_knock_line="",
            topic_lines={
                "fuse_trip": "At 23:09 trunk line three went dark while lobby lamps stayed lit. Only the service-desk breaker behind Arthur's counter can throw that single circuit.",
            },
            fallback_lines=("Ask about the 23:09 breaker drop, then check rooms 4, 6, and 8.",),
        ),
        "4": CharacterDef(
            ext="4",
            id="victor",
            name="Victor Crane",
            role="Lounge Jazz Pianist",
            room="Room 404",
            voice_id="Polly.Matthew-Neural",
            barge_in_style="rattles",
            base_trust=50,
            base_suspicion=15,
            base_composure=55,
            greeting="Room 404. Hey, even my radio blinked at 23:09 — stepped downstairs for ice and bumped straight into the bellman.",
            returning_greeting="Hey detective, check Arthur's gloves yet?",
            alibi_statement="Grabbing ice by the stairs when the lamps blinked.",
            barge_in_response="Hey, I'm on your side this time!",
            barge_in_slip_clue=None,
            barge_in_slip_line="",
            contradiction_clue_in=None,
            contradiction_clue_out=None,
            contradiction_line="",
            secret_knock_clue=None,
            secret_knock_line="",
            topic_lines={
                "soot_cuff": "At 23:14 Arthur was scrubbing fresh black coal soot off his white bellman gloves right by the basement boiler door.",
            },
            fallback_lines=("Ask what I saw on Arthur's gloves at 23:14.",),
        ),
        "6": CharacterDef(
            ext="6",
            id="clara",
            name="Clara Sterling",
            role="Estate Attorney",
            room="Room 406",
            voice_id="Polly.Amy-Neural",
            barge_in_style="hardens",
            base_trust=44,
            base_suspicion=22,
            base_composure=85,
            greeting="Sterling, 406. During the blackout someone opened the sub-basement vault box. My client demands discretion.",
            returning_greeting="Have you recovered the envelope?",
            alibi_statement="On the phone with Chicago dispatch when line three died.",
            barge_in_response="Keep your voice steady and do not talk over me.",
            barge_in_slip_clue=None,
            barge_in_slip_line="",
            contradiction_clue_in=None,
            contradiction_clue_out=None,
            contradiction_line="",
            secret_knock_clue=None,
            secret_knock_line="",
            topic_lines={
                "photo_negatives": "Blackmail photo negatives linking a dockworker witness — Arthur's own brother — were locked inside vault box 19.",
            },
            fallback_lines=("Ask about the missing vault negatives.",),
        ),
        "8": CharacterDef(
            ext="8",
            id="arthur",
            name="Arthur Bell",
            role="Night Bellman",
            room="Service Desk 408-B",
            voice_id="Polly.Brian-Neural",
            barge_in_style="flustered",
            base_trust=36,
            base_suspicion=58,
            base_composure=40,
            greeting="S-service desk! No sir, I never go down by the boiler — spiders give me the chills!",
            returning_greeting="Please sir, I told you my gloves are spotless...",
            alibi_statement="Never touched the breaker, never went down near the boiler, haven't got a key anyway—",
            barge_in_response="Ack—please don't cut in so fast!",
            barge_in_slip_clue="arthur_slip",
            barge_in_slip_line="Okay, okay! Stop! I do have an old copy of the basement key—my foreman forgot to collect it!",
            contradiction_clue_in="fuse_trip",
            contradiction_clue_out="arthur_cracked",
            contradiction_line=(
                "Oh god... Mabel knew it was the service-desk breaker at 23:09! "
                "They were blackmailing my kid brother with those negatives — I threw the switch to pull them out of the fire!"
            ),
            secret_knock_clue="ash_envelope",
            secret_knock_line="Star-nine... you're fair, detective. The charred manila envelope is tucked right behind boiler gauge #4 — I couldn't bring myself to burn the last frame.",
            topic_lines={},
            fallback_lines=("I don't know anything about any 23:09 breaker or coal soot!",),
        ),
    }

    return CaseDef(
        id="case-boiler",
        title="Midnight at the Boiler Line",
        subtitle="A silenced vault trunk at 23:09, white gloves stained with coal soot, and blackmail negatives.",
        year=1947,
        exchange="KLondike-5",
        victim_or_target="Safe-Deposit Box #19 Blackmail Negatives",
        culprit_id="arthur",
        culprit_name="Arthur Bell",
        motive_keywords=("blackmail", "brother", "negatives", "photo", "photos", "protect"),
        motive_label="Destroying blackmail photo negatives targeting his younger brother",
        key_evidence_ids=("fuse_trip", "arthur_cracked", "soot_cuff", "arthur_slip", "ash_envelope"),
        briefing="At 23:09 trunk line #3 dropped dead and blackmail negatives disappeared from Box #19.",
        closing_confession="Arthur removes his soot-stained gloves, lays the boiler key on the service counter, and quietly walks toward the lobby.",
        characters=characters,
        clues=clues,
    )


CASES: dict[str, CaseDef] = {
    c.id: c for c in (_build_case_408(), _build_case_velvet(), _build_case_boiler())
}

DEFAULT_CASE_ID = "case-408"
