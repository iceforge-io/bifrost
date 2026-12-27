"""Local trusted configuration; never accepted from the transport repository."""
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class GitConfig(Model):
    remote: str
    cache: str
    base: str = "main"


class ClientConfig(Model):
    git: GitConfig
    client_id: str
    private_key: str
    gateway_public_key: str
    state_dir: str
    poll_interval: float = Field(default=30, gt=0)
    wait_timeout: float = Field(default=600, gt=0)
    # A local approved catalog; no arbitrary remote discovery exposed to Claude.
    catalog: list["ToolSpec"] = Field(default_factory=list)


class ToolSpec(Model):
    server: str
    name: str
    description: str
    input_schema: dict[str, Any]
    result_schema: dict[str, Any]
    read_only: Literal[True] = True


class ServerSpec(Model):
    transport: Literal["stdio", "streamable-http"]
    command: str | None = None
    args: list[str] = Field(default_factory=list)
    url: str | None = None
    auth_token_env: str | None = None


class GatewayConfig(Model):
    git: GitConfig
    gateway_id: str
    private_key: str
    clients: dict[str, str]
    ledger: str
    poll_interval: float = Field(default=30, gt=0)
    max_concurrent_requests: int = Field(default=4, ge=1, le=32)
    mode: Literal["synthetic", "authorized"] = "synthetic"
    servers: dict[str, ServerSpec]
    tools: list[ToolSpec]
    grants: dict[str, list[str]]
    # Required operator assertion for a live deployment; not a substitute for approval.
    approval_reference: str | None = None


def read_config(path, model):
    return model.model_validate(yaml.safe_load(Path(path).read_text()))
