"""Strict, versioned and signed transport envelopes."""
import base64
import json
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Literal

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from pydantic import BaseModel, ConfigDict, Field, model_validator

REQUEST_LIMIT = 1024 * 1024
RESPONSE_LIMIT = 10 * 1024 * 1024
ID_RE = re.compile(r"REQ-[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\Z")
SHA_RE = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})\Z")


def now() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return "REQ-" + str(uuid.uuid4())


def check_id(value: str) -> str:
    if not ID_RE.fullmatch(value):
        raise ValueError("invalid request ID")
    return value


def branch(request_id: str) -> str:
    return "feature/" + check_id(request_id)


def canonical(value: Any) -> bytes:
    # Bifrost canonical JSON v1; not claimed to be RFC 8785 interoperable.
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def decode(raw: bytes, limit: int) -> Any:
    if len(raw) > limit:
        raise ValueError("envelope too large")
    return json.loads(raw, object_pairs_hook=_unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("invalid number")))


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Envelope(Strict):
    protocol_version: Literal["1.0"] = "1.0"
    request_id: str = Field(pattern=ID_RE)


class Request(Envelope):
    client_id: str = Field(min_length=1, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")
    created_at: datetime
    expires_at: datetime
    operation: Literal["tools/list", "tools/call"]
    server: str = Field(min_length=1, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")
    tool: str | None = Field(default=None, max_length=128)
    arguments: dict[str, Any] = Field(default_factory=dict)
    timeout_seconds: int = Field(default=60, ge=1, le=300)

    @model_validator(mode="after")
    def validate_request(self):
        if self.created_at.tzinfo is None or self.expires_at.tzinfo is None:
            raise ValueError("timezone required")
        if not self.created_at < self.expires_at:
            raise ValueError("invalid expiry")
        if (self.expires_at - self.created_at).total_seconds() > 3600:
            raise ValueError("maximum request lifetime is one hour")
        if self.operation == "tools/call" and not self.tool:
            raise ValueError("tool required")
        if self.operation == "tools/list" and (self.tool or self.arguments):
            raise ValueError("unexpected list arguments")
        return self


class Claim(Envelope):
    request_commit_sha: str = Field(pattern=SHA_RE)
    gateway_id: str
    claimed_at: datetime


class Response(Envelope):
    request_commit_sha: str = Field(pattern=SHA_RE)
    status: Literal["SUCCESS", "FAILED", "REJECTED", "EXPIRED", "UNCERTAIN"]
    completed_at: datetime
    result: dict[str, Any] | None = None
    error: str | None = Field(default=None, max_length=256)

    @model_validator(mode="after")
    def terminal_shape(self):
        if self.status == "SUCCESS":
            if self.result is None or self.error is not None:
                raise ValueError("successful result required")
        elif self.result is not None or self.error is None:
            raise ValueError("terminal error required")
        return self


def load_private(path: str) -> Ed25519PrivateKey:
    from pathlib import Path
    key = serialization.load_pem_private_key(Path(path).read_bytes(), password=None)
    if not isinstance(key, Ed25519PrivateKey):
        raise ValueError("Ed25519 required")
    return key


def load_public(path: str) -> Ed25519PublicKey:
    from pathlib import Path
    key = serialization.load_pem_public_key(Path(path).read_bytes())
    if not isinstance(key, Ed25519PublicKey):
        raise ValueError("Ed25519 required")
    return key


def sign(model: Envelope, role: str, key: Ed25519PrivateKey) -> bytes:
    payload = model.model_dump(mode="json")
    message = canonical({"role": role, "payload": payload})
    return canonical({"role": role, "payload": payload,
                      "signature": base64.b64encode(key.sign(message)).decode("ascii")})


def verify(raw: bytes, role: str, key: Ed25519PublicKey, model: type[Envelope],
           limit: int = REQUEST_LIMIT):
    obj = decode(raw, limit)
    if not isinstance(obj, dict) or set(obj) != {"role", "payload", "signature"}:
        raise ValueError("invalid signed envelope")
    if obj["role"] != role or not isinstance(obj["payload"], dict):
        raise ValueError("invalid signing role")
    key.verify(base64.b64decode(obj["signature"], validate=True),
               canonical({"role": role, "payload": obj["payload"]}))
    return model.model_validate_json(canonical(obj["payload"]))


def generate_keypair(private_path: str, public_path: str) -> None:
    import os
    from pathlib import Path
    key = Ed25519PrivateKey.generate()
    fd = os.open(private_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(key.private_bytes(serialization.Encoding.PEM,
                                  serialization.PrivateFormat.PKCS8,
                                  serialization.NoEncryption()))
    with Path(public_path).open("xb") as f:
        f.write(key.public_key().public_bytes(serialization.Encoding.PEM,
                                              serialization.PublicFormat.SubjectPublicKeyInfo))
