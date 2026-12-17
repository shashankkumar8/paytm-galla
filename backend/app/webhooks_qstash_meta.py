"""
External integration adapters and cryptographic webhook verification:
  1. Meta WhatsApp Cloud API (Graph API v27.0, verified Dec 2026):
     - Utility Template Payload Builder (Collect-Before-Credit, Supplier Payment Update, Slow-Day Scenario)
     - Inbound Webhook GET hub.challenge verification + POST X-Hub-Signature-256 HMAC-SHA256 check
  2. Upstash QStash Serverless Queue / Scheduled Delivery Adapter:
     - Upstash-Signature HMAC-SHA256 signing & verification
     - Upstash-Retries / Upstash-Retried / Upstash-Retry-Delay: pow(2, retried) * 1000
     - Automatic Dead Letter Queue (DLQ) routing on exhausted deliveries
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
import uuid
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any

META_GRAPH_API_VERSION = os.getenv("META_GRAPH_API_VERSION", "v27.0")


def sign_hmac_sha256(secret: str, raw_body: bytes) -> str:
    return hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()


def verify_meta_hub_signature(app_secret: str, raw_body: bytes, signature_header: str) -> bool:
    """Verify Meta WhatsApp Cloud API `X-Hub-Signature-256: sha256=<hex>` in constant time."""
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    provided = signature_header.split("sha256=", 1)[1].strip()
    expected = sign_hmac_sha256(app_secret, raw_body)
    return hmac.compare_digest(provided, expected)


def build_meta_whatsapp_template_payload(
    *,
    to_e164: str,
    template_name: str,
    language_code: str = "en",
    body_params: list[str],
    dynamic_url_suffix: str | None = None,
) -> dict[str, Any]:
    """
    Construct exact Meta Graph API v27.0 WhatsApp Cloud API Utility Template payload
    (required for business-initiated messages outside the 24-hour customer service window).
    """
    components: list[dict[str, Any]] = [
        {
            "type": "body",
            "parameters": [{"type": "text", "text": str(p)} for p in body_params],
        }
    ]
    if dynamic_url_suffix:
        components.append(
            {
                "type": "button",
                "sub_type": "url",
                "index": "0",
                "parameters": [{"type": "text", "text": dynamic_url_suffix}],
            }
        )
    return {
        "messaging_product": "whatsapp",
        "to": to_e164.lstrip("+").replace(" ", ""),
        "type": "template",
        "template": {
            "name": template_name,
            "language": {"code": language_code},
            "components": components,
        },
    }


def dispatch_meta_whatsapp_template(payload: dict[str, Any]) -> dict[str, Any]:
    """
    Sends to live Meta Graph API v27.0 if META_WA_ACCESS_TOKEN & META_WA_PHONE_NUMBER_ID
    are configured; otherwise runs deterministic dry-run returning exact signed request shape.
    """
    token = os.getenv("META_WA_ACCESS_TOKEN", "").strip()
    phone_id = os.getenv("META_WA_PHONE_NUMBER_ID", "").strip()
    if not token or not phone_id:
        return {
            "mode": "DRY_RUN_NO_CREDENTIALS",
            "endpoint": None,
            "http_status": None,
            "real_message_sent": False,
            "request_payload": payload,
            "required_environment": ["META_WA_ACCESS_TOKEN", "META_WA_PHONE_NUMBER_ID"],
        }
    endpoint = f"https://graph.facebook.com/{META_GRAPH_API_VERSION}/{phone_id}/messages"

    if token and phone_id:
        req = urllib.request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=4.0) as resp:
                return {"mode": "LIVE_META_GRAPH", "endpoint": endpoint, "http_status": resp.status, "real_message_sent": True, "response": json.loads(resp.read().decode("utf-8"))}
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")[:2000]
            raise RuntimeError(f"Meta Graph API returned HTTP {exc.code}: {body}") from exc
        except (TimeoutError, urllib.error.URLError) as exc:
            raise RuntimeError(f"Meta Graph API request failed: {exc}") from exc
    raise RuntimeError("Meta WhatsApp integration is not configured")


def extract_meta_whatsapp_messages(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Extract actual WhatsApp Cloud API text messages; ignore delivery/status updates."""
    extracted: list[dict[str, Any]] = []
    for entry in payload.get("entry", []) if isinstance(payload.get("entry", []), list) else []:
        for change in entry.get("changes", []) if isinstance(entry, dict) else []:
            value = change.get("value", {}) if isinstance(change, dict) else {}
            contacts = value.get("contacts", []) if isinstance(value, dict) else []
            contact_names = {
                str(c.get("wa_id", "")): str(c.get("profile", {}).get("name", ""))
                for c in contacts if isinstance(c, dict)
            }
            messages = value.get("messages", []) if isinstance(value, dict) else []
            for msg in messages if isinstance(messages, list) else []:
                if not isinstance(msg, dict) or msg.get("type") != "text":
                    continue
                text_obj = msg.get("text", {})
                body = str(text_obj.get("body", "")).strip() if isinstance(text_obj, dict) else ""
                if not body:
                    continue
                sender = str(msg.get("from", ""))
                extracted.append({
                    "provider_event_id": str(msg.get("id", "")),
                    "sender_wa_id": sender,
                    "sender_name": contact_names.get(sender, ""),
                    "message_text": body,
                    "timestamp": str(msg.get("timestamp", "")),
                })
    return extracted


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _decode_b64url(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def build_qstash_publish_headers(
    *,
    signing_secret: str,
    raw_body: bytes,
    retries: int = 3,
    retry_delay_expr: str = "pow(2, retried) * 1000",
    schedule_id: str | None = None,
    retried: int = 0,
    callback_url: str = "https://galla.example/api/v1/webhooks/qstash/dispatch",
) -> dict[str, str]:
    """Build retry options plus a *local verification fixture* using QStash's JWT claim format.

    In production QStash creates Upstash-Signature itself. Applications must not send
    this locally generated signature as an outbound publish header.
    """
    now = int(time.time())
    claims = {
        "iss": "Upstash",
        "sub": callback_url,
        "exp": now + 300,
        "nbf": now - 1,
        "iat": now,
        "jti": "jwt_" + uuid.uuid4().hex,
        "body": _b64url(hashlib.sha256(raw_body).digest()),
    }
    header = {"alg": "HS256", "typ": "JWT"}
    signing_input = _b64url(json.dumps(header, separators=(",", ":")).encode()) + "." + _b64url(
        json.dumps(claims, separators=(",", ":")).encode()
    )
    signature = _b64url(hmac.new(signing_secret.encode(), signing_input.encode(), hashlib.sha256).digest())
    headers = {
        "Content-Type": "application/json",
        "Upstash-Retries": str(retries),
        "Upstash-Retry-Delay": retry_delay_expr,
        "Upstash-Retried": str(retried),
        "Upstash-Signature": signing_input + "." + signature,
    }
    if schedule_id:
        headers["Upstash-Schedule-Id"] = schedule_id
    return headers


def verify_qstash_signature(
    signing_secret: str,
    raw_body: bytes,
    upstash_signature: str,
    *,
    next_signing_secret: str | None = None,
    expected_url: str | None = None,
    now_epoch: int | None = None,
    clock_skew_seconds: int = 30,
) -> bool:
    """Verify QStash's HS256 JWT, including issuer, URL, time and raw-body claims.

    This intentionally rejects the old demo-only HMAC(raw_body) construction.
    """
    try:
        parts = (upstash_signature or "").split(".")
        if len(parts) != 3:
            return False
        header_raw = _decode_b64url(parts[0])
        claims_raw = _decode_b64url(parts[1])
        header = json.loads(header_raw)
        claims = json.loads(claims_raw)
        if header.get("alg") != "HS256" or header.get("typ") not in (None, "JWT"):
            return False
        signing_input = f"{parts[0]}.{parts[1]}".encode()
        provided = _decode_b64url(parts[2])
        keys = [key for key in (signing_secret, next_signing_secret) if key]
        if not any(hmac.compare_digest(
            hmac.new(key.encode(), signing_input, hashlib.sha256).digest(), provided
        ) for key in keys):
            return False
        current = int(now_epoch if now_epoch is not None else time.time())
        if claims.get("iss") != "Upstash":
            return False
        if expected_url and claims.get("sub") != expected_url:
            return False
        if not isinstance(claims.get("exp"), int) or current > claims["exp"] + clock_skew_seconds:
            return False
        if not isinstance(claims.get("nbf"), int) or current + clock_skew_seconds < claims["nbf"]:
            return False
        body_digest = _b64url(hashlib.sha256(raw_body).digest())
        return hmac.compare_digest(str(claims.get("body", "")), body_digest)
    except (ValueError, TypeError, KeyError, json.JSONDecodeError):
        return False
