"""Twilio webhook signature verification, XML-escaped TwiML builders for both
ConversationRelay and Media Streams, and outbound REST call initiation.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Mapping


def xml_escape(value: str) -> str:
    """Escape text for safe insertion inside XML elements and quoted attributes."""
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )


def compute_twilio_signature(
    auth_token: str,
    url: str,
    params: Mapping[str, str] | None = None,
) -> str:
    """Compute Twilio's HMAC-SHA1 X-Twilio-Signature header value.

    Matches Twilio's documented algorithm: concatenate the exact full request URL
    with POST form key/value pairs sorted lexicographically by key name, sign with
    HMAC-SHA1 using `auth_token`, and base64-encode the digest.
    """
    payload = url
    if params:
        for key in sorted(params.keys()):
            payload += f"{key}{params[key]}"
    digest = hmac.new(
        auth_token.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha1,
    ).digest()
    return base64.b64encode(digest).decode("ascii")


def verify_twilio_signature(
    auth_token: str,
    url: str,
    signature: str | None,
    params: Mapping[str, str] | None = None,
) -> bool:
    """Constant-time verification of X-Twilio-Signature."""
    if not auth_token or not signature:
        return False
    expected = compute_twilio_signature(auth_token, url, params)
    return hmac.compare_digest(expected, signature.strip())


def build_conversation_relay_twiml(
    ws_url: str,
    *,
    welcome_greeting: str,
    voice: str = "Polly.Joanna-Neural",
    language: str = "en-US",
    tts_provider: str = "Amazon",
    transcription_provider: str = "Deepgram",
    dtmf_detection: bool = True,
    interruptible: bool = True,
    action_url: str | None = None,
    custom_params: Mapping[str, str] | None = None,
) -> str:
    """Generate TwiML for a live Twilio ConversationRelay NPC call."""
    connect_attrs = f' action="{xml_escape(action_url)}"' if action_url else ""
    relay_attrs = [
        f'url="{xml_escape(ws_url)}"',
        f'ttsProvider="{xml_escape(tts_provider)}"',
        f'voice="{xml_escape(voice)}"',
        f'language="{xml_escape(language)}"',
        f'transcriptionProvider="{xml_escape(transcription_provider)}"',
        f'welcomeGreeting="{xml_escape(welcome_greeting)}"',
        f'dtmfDetection="{"true" if dtmf_detection else "false"}"',
        f'interruptible="{"true" if interruptible else "false"}"',
    ]
    inner_lines: list[str] = []
    if custom_params:
        for k, v in sorted(custom_params.items()):
            inner_lines.append(
                f'      <Parameter name="{xml_escape(k)}" value="{xml_escape(v)}" />'
            )

    if inner_lines:
        inner = "\n" + "\n".join(inner_lines) + "\n    "
        relay_xml = f"    <ConversationRelay {' '.join(relay_attrs)}>{inner}</ConversationRelay>"
    else:
        relay_xml = f"    <ConversationRelay {' '.join(relay_attrs)} />"

    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        "<Response>\n"
        f"  <Connect{connect_attrs}>\n"
        f"{relay_xml}\n"
        "  </Connect>\n"
        "</Response>\n"
    )


def build_media_stream_twiml(
    ws_url: str,
    *,
    intro_line: str = "Connecting you to Meridian Switchboard, Exchange Klondike Five.",
    stream_name: str = "switchboard-1947-audio",
    custom_params: Mapping[str, str] | None = None,
) -> str:
    """Generate TwiML for a bidirectional Twilio Media Streams 8 kHz mu-law call."""
    params_xml = ""
    if custom_params:
        items = [
            f'      <Parameter name="{xml_escape(k)}" value="{xml_escape(v)}" />'
            for k, v in sorted(custom_params.items())
        ]
        params_xml = "\n" + "\n".join(items) + "\n    "

    stream_tag = (
        f'    <Stream name="{xml_escape(stream_name)}" url="{xml_escape(ws_url)}">{params_xml}</Stream>'
        if params_xml
        else f'    <Stream name="{xml_escape(stream_name)}" url="{xml_escape(ws_url)}" />'
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        "<Response>\n"
        f'  <Say voice="Polly.Joanna-Neural">{xml_escape(intro_line)}</Say>\n'
        "  <Connect>\n"
        f"{stream_tag}\n"
        "  </Connect>\n"
        "</Response>\n"
    )


def build_error_twiml(message: str = "The switchboard line went dead. Please call back.") -> str:
    """Graceful TwiML fallback if the session encounters an unrecoverable error."""
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        "<Response>\n"
        f'  <Say voice="Polly.Joanna-Neural">{xml_escape(message)}</Say>\n'
        "  <Hangup />\n"
        "</Response>\n"
    )


def initiate_outbound_call(
    *,
    to_number: str,
    from_number: str,
    twiml_url: str,
    account_sid: str | None = None,
    auth_token: str | None = None,
    status_callback: str | None = None,
    timeout_sec: float = 10.0,
) -> dict[str, object]:
    """Trigger an outbound Twilio Voice call (or return a structured sandbox receipt
    when TWILIO_ACCOUNT_SID / TWILIO_AUTH_TOKEN are unset).
    """
    clean_to = to_number.strip()
    if not clean_to.startswith("+") or len(clean_to) < 8 or not clean_to[1:].isdigit():
        raise ValueError("to_number must be valid E.164 format (e.g. +14155550199)")

    if not account_sid or not auth_token or not from_number:
        return {
            "mode": "sandbox",
            "status": "queued_simulated",
            "sid": "CA" + hashlib.sha256(f"{clean_to}:{twiml_url}".encode()).hexdigest()[:32],
            "to": clean_to,
            "from": from_number or "+15550101947",
            "twiml_url": twiml_url,
            "note": "Set TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, and TWILIO_PHONE_NUMBER to place a live PSTN call.",
        }

    endpoint = f"https://api.twilio.com/2010-04-01/Accounts/{urllib.parse.quote(account_sid)}/Calls.json"
    form_data = {"To": clean_to, "From": from_number.strip(), "Url": twiml_url}
    if status_callback:
        form_data["StatusCallback"] = status_callback
    encoded = urllib.parse.urlencode(form_data).encode("utf-8")

    creds = base64.b64encode(f"{account_sid}:{auth_token}".encode("utf-8")).decode("ascii")
    req = urllib.request.Request(
        endpoint,
        data=encoded,
        method="POST",
        headers={
            "Authorization": f"Basic {creds}",
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            return {
                "mode": "live",
                "status": body.get("status", "queued"),
                "sid": body.get("sid", ""),
                "to": clean_to,
                "from": from_number,
                "twiml_url": twiml_url,
            }
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:300]
        raise RuntimeError(f"Twilio REST error HTTP {exc.code}: {detail}") from exc
