"""Declared infrastructure, from `terraform show -json`. One reader for every cloud that has a provider."""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

# Only these fields are kept. Everything else is dropped before it reaches the hub.
KEEP = {
    "name", "bucket", "location", "region", "tags", "encrypted", "storage_encrypted", "kms_key_id", "rule", "apply_server_side_encryption_by_default",
    "sse_algorithm", "https_traffic_only_enabled", "infrastructure_encryption_enabled", "min_tls_version", "public_network_access_enabled", "publicly_accessible",
    "engine", "engine_version", "instance_class", "multi_az", "versioning", "enabled", "encryption", "block_public_acls", "block_public_policy", "private", "zone",
    "availability_zone", "machine_type", "account_tier", "account_replication_type", "status", "type", "size", "deletion_protection", "backup_retention_period",
}  # fmt: skip


def _clean(values: Any, sensitive: Any) -> Any:
    """Drop what the provider marks as sensitive, and what is not on the list."""
    if sensitive is True:
        return None
    if isinstance(values, dict):
        marks = sensitive if isinstance(sensitive, dict) else {}
        kept = {k: _clean(v, marks.get(k)) for k, v in values.items() if k in KEEP}
        return {k: v for k, v in kept.items() if v is not None}
    if isinstance(values, list):
        rows = sensitive if isinstance(sensitive, list) else []
        cleaned = [_clean(v, rows[n] if n < len(rows) else None) for n, v in enumerate(values)]
        return [v for v in cleaned if v is not None]
    return values


def _tag_names(values: dict[str, Any], sensitive: Any) -> dict[str, Any]:
    """Tag names are useful; tag values may hold anything, so only the names stay."""
    hidden = isinstance(sensitive, dict) and sensitive.get("tags") is True
    return {"tags": sorted(values["tags"])} if isinstance(values.get("tags"), dict) and not hidden else {}


def _modules(module: dict[str, Any]) -> Iterator[dict[str, Any]]:
    yield from module.get("resources", [])
    for child in module.get("child_modules", []):
        yield from _modules(child)


def resources(text: str) -> list[dict[str, Any]]:
    """Read a state or a plan. Resources that a plan removes are not there."""
    body = json.loads(text)
    if "format_version" not in body:
        raise ValueError("this is not the output of `terraform show -json`")
    planned = "planned_values" in body
    root = (body["planned_values"] if planned else body.get("values") or {}).get("root_module", {})
    found = []
    for r in _modules(root):
        if r.get("mode") == "managed":
            raw, marks = r.get("values") or {}, r.get("sensitive_values")
            values = (_clean({k: v for k, v in raw.items() if k != "tags"}, marks) or {}) | _tag_names(raw, marks)
            provider = r.get("provider_name", "").rsplit("/", 1)[-1]
            found.append(
                {"address": r["address"], "type": r["type"], "provider": provider, "values": values, "declared": True}
            )
    return found
