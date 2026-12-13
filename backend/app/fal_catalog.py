"""
Full Fal model catalog.

The curated dropdown stays the default. This module lists every model from
https://api.fal.ai/v1/models, caches it, and turns one model's OpenAPI input
schema into a small form. Running a model uploads local files, calls fal,
and saves whatever images, video, or audio come back.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlencode, urlparse

import httpx

from app.config import data_root
from app.fal.client import (
    FalClientError,
    download_url,
    subscribe,
    upload_file,
)
from app.fal.outputs import plan_output_files, save_planned_files
from app.library import is_allowed_path
from app.naming import job_media_dir, make_output_stem, timestamp_now, unique_path
from app.pricing import extract_cost_usd_from_response, format_cost_label

_API = "https://api.fal.ai/v1/models"
_CACHE_NAME = "fal_models_cache.json"
_SCHEMA_NAME = "fal_schema_cache.json"
_LIST_TTL_S = 6 * 3600
_SCHEMA_TTL_S = 6 * 3600
_SKIP_FIELDS = frozenset({"sync_mode"})
_MEDIA_EXT = (
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".gif",
    ".mp4",
    ".mov",
    ".webm",
    ".m4v",
    ".mp3",
    ".wav",
    ".m4a",
    ".ogg",
    ".flac",
    ".aac",
    ".svg",
    ".zip",
)


def _cache_dir() -> Path:
    path = data_root() / "data"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _read_json(path: Path) -> dict[str, Any] | None:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return raw if isinstance(raw, dict) else None


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload), encoding="utf-8")


def _get_json(url: str) -> dict[str, Any]:
    try:
        response = httpx.get(url, timeout=60.0, headers={"Accept": "application/json"})
        response.raise_for_status()
        body = response.json()
    except httpx.HTTPError as exc:
        raise FalClientError(f"Fal catalog request failed: {exc}") from exc
    if not isinstance(body, dict):
        raise FalClientError("Fal catalog returned an unexpected payload.")
    return body


def fetch_model_list() -> list[dict[str, Any]]:
    """Page through the live catalog. OpenAPI is not expanded here."""
    rows: list[dict[str, Any]] = []
    cursor = ""
    for _ in range(80):
        query: dict[str, str] = {"limit": "50"}
        if cursor:
            query["cursor"] = cursor
        body = _get_json(f"{_API}?{urlencode(query)}")
        batch = body.get("models") or []
        if not isinstance(batch, list):
            break
        for item in batch:
            if not isinstance(item, dict):
                continue
            meta = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
            endpoint = str(item.get("endpoint_id") or "").strip()
            if not endpoint:
                continue
            description = str(meta.get("description") or "").strip()
            if len(description) > 280:
                description = description[:277].rstrip() + "…"
            rows.append(
                {
                    "endpoint_id": endpoint,
                    "name": str(meta.get("display_name") or endpoint),
                    "category": str(meta.get("category") or "other"),
                    "description": description,
                    "status": str(meta.get("status") or ""),
                    "date": str(meta.get("date") or ""),
                }
            )
        if not body.get("has_more"):
            break
        cursor = str(body.get("next_cursor") or "")
        if not cursor:
            break
    if not rows:
        raise FalClientError("Fal catalog came back empty.")
    return rows


def load_model_list(*, refresh: bool = False) -> dict[str, Any]:
    path = _cache_dir() / _CACHE_NAME
    cached = _read_json(path)
    fresh = False
    age = _LIST_TTL_S + 1
    if cached and isinstance(cached.get("models"), list):
        try:
            age = time.time() - float(cached.get("fetched_at") or 0)
        except (TypeError, ValueError):
            age = _LIST_TTL_S + 1
    if refresh or cached is None or age > _LIST_TTL_S:
        models = fetch_model_list()
        cached = {"fetched_at": time.time(), "models": models}
        _write_json(path, cached)
        fresh = True
    models = list(cached.get("models") or [])
    categories = sorted({str(row.get("category") or "other") for row in models})
    return {
        "fetched_at": cached.get("fetched_at"),
        "refreshed": fresh,
        "count": len(models),
        "categories": categories,
        "models": models,
    }


def _input_schema(openapi: dict[str, Any]) -> dict[str, Any]:
    schemas = ((openapi.get("components") or {}).get("schemas") or {})
    if isinstance(schemas, dict):
        for name, schema in schemas.items():
            if not isinstance(schema, dict):
                continue
            low = str(name).lower()
            if low == "input" or low.endswith("input"):
                return schema
    for item in (openapi.get("paths") or {}).values():
        if not isinstance(item, dict):
            continue
        post = item.get("post") or {}
        content = ((post.get("requestBody") or {}).get("content") or {})
        schema = ((content.get("application/json") or {}).get("schema") or {})
        if isinstance(schema, dict) and schema:
            return schema
    return {}


def _unwrap(prop: dict[str, Any]) -> dict[str, Any]:
    """Prefer the first typed branch of anyOf/oneOf, keeping enum when present."""
    if prop.get("enum") or prop.get("type"):
        return prop
    for key in ("anyOf", "oneOf"):
        options = prop.get(key)
        if not isinstance(options, list):
            continue
        chosen: dict[str, Any] | None = None
        for option in options:
            if not isinstance(option, dict):
                continue
            if option.get("enum") or option.get("type") not in (None, "null"):
                chosen = option
                break
        if chosen:
            merged = dict(prop)
            merged.update({k: v for k, v in chosen.items() if v is not None})
            return merged
    return prop


def schema_to_fields(schema: dict[str, Any]) -> list[dict[str, Any]]:
    """Turn an OpenAPI object schema into form rows the UI can render."""
    required = {str(name) for name in (schema.get("required") or [])}
    props = schema.get("properties") if isinstance(schema.get("properties"), dict) else {}
    fields: list[dict[str, Any]] = []
    for name, raw in props.items():
        if name in _SKIP_FIELDS or not isinstance(raw, dict):
            continue
        prop = _unwrap(raw)
        kind = "text"
        enum = prop.get("enum") if isinstance(prop.get("enum"), list) else None
        prop_type = prop.get("type")
        items = prop.get("items") if isinstance(prop.get("items"), dict) else {}
        if enum and prop_type in (None, "string", "integer", "number"):
            kind = "select"
        elif prop_type == "boolean":
            kind = "boolean"
        elif prop_type == "integer":
            kind = "integer"
        elif prop_type == "number":
            kind = "number"
        elif prop_type == "array" and (items.get("type") == "string" or str(name).endswith("urls")):
            kind = "urls"
        elif prop_type == "array" or prop_type == "object":
            kind = "json"
        elif str(name).endswith("_url"):
            kind = "file"
        description = str(prop.get("description") or "").strip()
        if len(description) > 220:
            description = description[:217].rstrip() + "…"
        default = prop.get("default")
        fields.append(
            {
                "name": str(name),
                "kind": kind,
                "required": str(name) in required,
                "enum": [item for item in enum if item is not None] if enum else [],
                "default": default,
                "description": description,
                "minimum": prop.get("minimum"),
                "maximum": prop.get("maximum"),
            }
        )
    return fields


def load_model_schema(endpoint_id: str, *, refresh: bool = False) -> dict[str, Any]:
    endpoint = (endpoint_id or "").strip().strip("/")
    if not endpoint or " " in endpoint or "://" in endpoint:
        raise FalClientError("Pick a Fal model id.")
    path = _cache_dir() / _SCHEMA_NAME
    cache = _read_json(path) or {"models": {}}
    models = cache.get("models") if isinstance(cache.get("models"), dict) else {}
    cached = models.get(endpoint) if isinstance(models.get(endpoint), dict) else None
    age = _SCHEMA_TTL_S + 1
    if cached:
        try:
            age = time.time() - float(cached.get("fetched_at") or 0)
        except (TypeError, ValueError):
            age = _SCHEMA_TTL_S + 1
    if refresh or cached is None or age > _SCHEMA_TTL_S:
        query = urlencode(
            {"endpoint_id": endpoint, "expand": "openapi-3.0", "limit": "1"}
        )
        body = _get_json(f"{_API}?{query}")
        found = None
        for item in body.get("models") or []:
            if isinstance(item, dict) and item.get("endpoint_id") == endpoint:
                found = item
                break
        if found is None:
            raise FalClientError(f"Fal has no model named {endpoint}.")
        openapi = found.get("openapi") if isinstance(found.get("openapi"), dict) else {}
        if not openapi:
            raise FalClientError(f"Fal did not return an input schema for {endpoint}.")
        meta = found.get("metadata") if isinstance(found.get("metadata"), dict) else {}
        cached = {
            "fetched_at": time.time(),
            "endpoint_id": endpoint,
            "name": str(meta.get("display_name") or endpoint),
            "category": str(meta.get("category") or ""),
            "description": str(meta.get("description") or ""),
            "fields": schema_to_fields(_input_schema(openapi)),
        }
        models[endpoint] = cached
        cache["models"] = models
        _write_json(path, cache)
    return {
        "endpoint_id": cached.get("endpoint_id") or endpoint,
        "name": cached.get("name") or endpoint,
        "category": cached.get("category") or "",
        "description": cached.get("description") or "",
        "fields": list(cached.get("fields") or []),
    }


def _coerce(field: dict[str, Any], value: Any) -> Any:
    if value is None:
        return None
    kind = field.get("kind")
    if kind == "boolean":
        if isinstance(value, bool):
            return value
        return str(value).strip().lower() in ("1", "true", "yes", "on")
    if kind == "integer":
        if value == "" or value is None:
            return None
        return int(value)
    if kind == "number":
        if value == "" or value is None:
            return None
        return float(value)
    if kind == "urls":
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        text = str(value).strip()
        if not text:
            return []
        chunks = [part.strip() for part in text.replace("\n", ",").split(",")]
        return [part for part in chunks if part]
    if kind == "json":
        if isinstance(value, (dict, list)):
            return value
        text = str(value).strip()
        if not text:
            return None
        return json.loads(text)
    if kind == "select":
        return value
    text = str(value).strip()
    return text or None


def _local_or_url(value: str) -> str:
    raw = (value or "").strip()
    if not raw:
        return ""
    if raw.startswith("http://") or raw.startswith("https://") or raw.startswith("data:"):
        return raw
    path = Path(raw)
    if not path.is_file() or not is_allowed_path(path):
        raise FalClientError(f"File is not in the library: {raw}")
    return upload_file(path)


def _apply_files(arguments: dict[str, Any], files: dict[str, Any] | None) -> list[str]:
    """Upload local paths named in ``files`` and drop the resulting URLs into arguments."""
    uploaded: list[str] = []
    for key, raw in (files or {}).items():
        name = str(key).strip()
        if not name:
            continue
        if isinstance(raw, list):
            urls = []
            for item in raw:
                url = _local_or_url(str(item))
                if url:
                    urls.append(url)
                    uploaded.append(url)
            if urls:
                arguments[name] = urls
            continue
        url = _local_or_url(str(raw or ""))
        if url:
            arguments[name] = url
            uploaded.append(url)
    return uploaded


def _collect_urls(node: Any, found: list[str]) -> None:
    if isinstance(node, dict):
        for key in ("url", "file_url"):
            value = node.get(key)
            if isinstance(value, str) and value.startswith("http"):
                found.append(value)
        for value in node.values():
            _collect_urls(value, found)
        return
    if isinstance(node, list):
        for value in node:
            _collect_urls(value, found)
        return
    if isinstance(node, str) and node.startswith("http"):
        path = urlparse(node).path.lower()
        if path.endswith(_MEDIA_EXT):
            found.append(node)


def run_model(
    endpoint_id: str,
    arguments: dict[str, Any] | None,
    *,
    files: dict[str, Any] | None = None,
    output_dir: str | Path,
) -> dict[str, Any]:
    endpoint = (endpoint_id or "").strip().strip("/")
    schema = load_model_schema(endpoint)
    fields = {str(field["name"]): field for field in schema.get("fields") or []}
    args: dict[str, Any] = {}
    for key, value in (arguments or {}).items():
        field = fields.get(str(key))
        if field is None:
            continue
        try:
            coerced = _coerce(field, value)
        except (TypeError, ValueError, json.JSONDecodeError) as exc:
            raise FalClientError(f"{key}: {exc}") from exc
        if coerced is None or coerced == "" or coerced == []:
            continue
        args[key] = coerced
    uploaded = _apply_files(args, files)
    missing = [
        name
        for name, field in fields.items()
        if field.get("required") and name not in args
    ]
    if missing:
        raise FalClientError(
            "This model still needs: " + ", ".join(missing) + "."
        )
    started = time.perf_counter()
    result = subscribe(endpoint, args)
    elapsed = time.perf_counter() - started
    stamp = timestamp_now()
    media_dir = job_media_dir(output_dir, stamp=stamp)
    stem = make_output_stem("fal", endpoint.split("/")[-1], stamp=stamp, kind="fal")
    planned = plan_output_files(result)
    if planned is not None:
        def _pull(url: str, dest: Path) -> None:
            download_url(url, dest, timeout=900.0)

        saved, save_errors = save_planned_files(planned, media_dir, stem, _pull)
        if not saved:
            detail = save_errors[0] if save_errors else "Fal finished but did not return a file."
            raise FalClientError(detail)
        exact = extract_cost_usd_from_response(result)
        cost = format_cost_label(exact, estimate=exact is None) if exact is not None else ""
        return {
            "ok": True,
            "paths": saved,
            "cost": cost,
            "duration_sec": round(elapsed, 3),
            "model": schema.get("name") or endpoint,
            "endpoint": endpoint,
            "notes": [f"Ran {endpoint} from the full Fal catalog."] + save_errors,
        }
    urls: list[str] = []
    _collect_urls(result, urls)
    seen: set[str] = set()
    outputs: list[str] = []
    for url in urls:
        if url in seen or url in uploaded:
            continue
        seen.add(url)
        outputs.append(url)
    if not outputs:
        raise FalClientError("Fal finished but did not return a file.")
    saved: list[str] = []
    for index, url in enumerate(outputs, start=1):
        path = urlparse(url).path.lower()
        ext = next((item for item in _MEDIA_EXT if path.endswith(item)), ".bin")
        if ext == ".jpeg":
            ext = ".jpg"
        dest = unique_path(
            media_dir,
            stem,
            ext,
            index=index if len(outputs) > 1 else None,
        )
        download_url(url, dest, timeout=900.0)
        saved.append(str(dest.resolve()))
    exact = extract_cost_usd_from_response(result)
    cost = format_cost_label(exact, estimate=exact is None) if exact is not None else ""
    return {
        "ok": True,
        "paths": saved,
        "cost": cost,
        "duration_sec": round(elapsed, 3),
        "model": schema.get("name") or endpoint,
        "endpoint": endpoint,
        "notes": [f"Ran {endpoint} from the full Fal catalog."],
    }
