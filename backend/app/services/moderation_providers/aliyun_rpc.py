"""Minimal Aliyun RPC request signer (Green / TextModeration)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import uuid
from datetime import UTC, datetime
from typing import Any
from urllib.parse import quote

import httpx


def _percent_encode(value: str) -> str:
    return quote(value, safe="~")


def _sign(access_key_secret: str, params: dict[str, str]) -> str:
    sorted_params = sorted(params.items())
    canonicalized = "&".join(f"{_percent_encode(k)}={_percent_encode(v)}" for k, v in sorted_params)
    string_to_sign = f"POST&{_percent_encode('/')}&{_percent_encode(canonicalized)}"
    digest = hmac.new(
        f"{access_key_secret}&".encode(),
        string_to_sign.encode(),
        hashlib.sha1,
    ).digest()
    return base64.b64encode(digest).decode()


def rpc_post(
    *,
    region: str,
    access_key_id: str,
    access_key_secret: str,
    action: str,
    version: str,
    service: str,
    service_parameters: dict[str, Any],
    timeout: float,
) -> dict[str, Any]:
    host = f"green-cip.{region}.aliyuncs.com"
    params: dict[str, str] = {
        "Format": "JSON",
        "Version": version,
        "AccessKeyId": access_key_id,
        "SignatureMethod": "HMAC-SHA1",
        "Timestamp": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "SignatureVersion": "1.0",
        "SignatureNonce": uuid.uuid4().hex,
        "Action": action,
        "Service": service,
        "ServiceParameters": json.dumps(service_parameters, ensure_ascii=False, separators=(",", ":")),
    }
    params["Signature"] = _sign(access_key_secret, params)

    with httpx.Client(timeout=timeout) as client:
        resp = client.post(f"https://{host}/", data=params)
        resp.raise_for_status()
        data = resp.json()
    return data
