"""Build the public demo bundle a copied AI26 dashboard runs from (issue #342).

The development dashboard reads the private database. A copy on a public server must not: it
cannot reach that database, must not hold credentials, and must not show row-level material the
study has not approved. This script produces the one artefact such a copy needs:

    records.jsonl   canonical-shaped records, reduced to an explicit allowlist of fields
    graph.json      optional AnalyticalGraph export (DNA/SNA layers), if one is published
    manifest.json   counts, source window, as-of timestamp, code revision and sha256 per file
    README.md       what the bundle is and what it deliberately does not contain

Two modes, and the safe one is the default:

- ``--synthetic`` (default) writes a small invented dataset. It proves the packaging and lets a
  copy be smoke-tested before any real data is approved.
- ``--from-mongo --approve-scope`` reads the private store. The second flag is not ceremony: it is
  the operator recording that Tomi approved this exact data scope for public release.

What never leaves the private side, regardless of flags: the raw capture payload, provenance
internals, review state, native ids, Mongo ids, credentials, endpoints and any media reference.
Every emitted record keeps ``source_url`` — the canonical identity — and its timestamps, because
without them nothing on the dashboard can be dated or traced.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from collections.abc import Iterable, Mapping, Sequence
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any

#: Record fields a public demo may show. Everything else is dropped, not blanked: a key that is
#: absent cannot be re-enabled by a later change in a UI layer.

ALLOWED_SOURCE = (
    "platform",
    "role",
    "public_identity",
    "relevance",
    "country",
    "author",
    "author_fullname",
    "created_at",
    "language",
    "arena",
    "title",
)
ALLOWED_CONTENT = ("title", "text", "language")

#: Arenas whose members speak in a public role: an MP or a party acting as itself is named in the
#: record. Everyone else in the corpus is an ordinary person commenting on politics, and a
#: demonstration dashboard is not a reason to publish a private individual's handle. The allowlist
#: above says a record is in scope; it does not say its speaker is a public figure.
PUBLIC_ROLE_ARENAS = frozenset({"elites", "parliamentary"})


def pseudonymise(value: str) -> str:
    """Return a stable, non-reversible handle so one speaker's records still group together.

    Stable because the dashboard's actor views count distinct speakers; non-reversible because
    the bundle is public and the underlying handle never leaves the private store. The prefix and
    width are fixed: already-published bundles carry ``anon:`` plus ten hex characters, and a
    change here would silently split one speaker into two identities across bundle versions.
    Idempotent: an already-pseudonymised value passes through unchanged, so applying the export
    step twice cannot re-hash a handle into a second identity.
    """
    if value.startswith("anon:"):
        return value
    digest = hashlib.sha256(value.strip().casefold().encode("utf-8")).hexdigest()
    return f"anon:{digest[:10]}"


#: Platforms a public bundle may carry out of the box. ``unknown`` is deliberately absent: a record whose
#: platform could not be identified at capture is not a record the study has decided to publish, and a demo
#: bundle that silently includes those quietly widens the approved scope.
DEFAULT_PLATFORMS = (
    "arxiv",
    "bluesky",
    "mastodon",
    "openalex",
    "podcast",
    "reddit",
    "rss",
    "web",
    "x",
    "youtube",
)
BUNDLE_PLATFORM_DEFAULT = DEFAULT_PLATFORMS
ALLOWED_ANALYSIS = (
    "summary",
    "topics",
    "themes",
    "formations",
    "nodal_points",
    "empty_signifier_candidates",
    "floating_signifiers",
    "equivalence_chains",
    "difference_chains",
    "antagonisms",
    "frontiers",
    "entities",
    "entity_mentions",
    "signifiers",
    "relations",
    "collective_subjects",
    "imaginaries",
    "affects",
    "stances",
    "sentiments",
    "uncertainty",
    "abstentions",
    "status",
)


#: Keys that are internal bookkeeping **wherever they appear**, including inside a nested discourse
#: object or relation. The allowlists above only govern the top level of source/content/analysis, so
#: without this every ``analysis.affects[]`` entry still carried ``review_status``, ``provenance_id``
#: and ``evidence_ids`` — review state and private evidence identifiers in a bundle whose whole point
#: is that they stay private (#342).
PRIVATE_KEYS = frozenset(
    {
        "object_id",
        "relation_id",
        "evidence_ids",
        "evidence_id",
        "provenance_id",
        "review_status",
        "codebook_refs",
        "metadata",
        "id",
        "ref",
        "from_id",
        "to_id",
    }
)

#: A nested object keeps only what a visitor may read: the label and the reading, not the machinery
#: that produced it. Applied recursively, so a list of relations is reduced object by object.
ALLOWED_OBJECT = (
    "label",
    "kind",
    "description",
    "confidence",
    "uncertainty",
    "relation_type",
)


# Issue #366 (B1): the public bundle may read exactly these collections, each one scoped to
# project_id=ai26. Every read in this file goes through `collection()` below, and a name outside the
# allowlist is refused instead of silently exporting from whatever table a future edit names --
# the same database also holds ep2024, ep24_dataframe, brazil26 and every EP24 reprocess table.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from laclaugpt_visualization.result_selection import select_current_results

AI26_COLLECTIONS = {
    "graph_meta": "kg_meta",
    "graph_nodes": "kg_nodes",
    "graph_edges": "kg_edges",
    "records": "ai26__records",
    "analyses": "ai26__analysis_results",
}


def collection(db: Any, role: str, *, override: str | None = None) -> Any:
    """The only way this exporter may name a collection.

    `override` exists for tests and for a future rename, and it is validated against the same
    allowlist: an operator cannot aim the exporter at another project's data by passing a flag.
    """
    if role not in AI26_COLLECTIONS:
        raise SystemExit(f"refusing to export: unknown collection role {role!r}")
    name = override or AI26_COLLECTIONS[role]
    if name not in set(AI26_COLLECTIONS.values()):
        raise SystemExit(
            f"refusing to export from {name!r}: not an AI26 collection "
            f"(allowed: {', '.join(sorted(AI26_COLLECTIONS.values()))})"
        )
    return db[name]

#: Graph fields a public copy needs for the Networks view. The upstream `kg_*` rows carry
#: provenance (including evidence ids), review status and internal properties; those are
#: deliberately not part of the public artifact.
PUBLIC_GRAPH_META = frozenset({"project_id", "schema_version", "base_uri", "snapshot_sha256"})
PUBLIC_NODE = (
    "id",
    "kind",
    "label",
    "layer",
    "uri",
    "valid_from",
    "valid_to",
    "assertion_kind",
)
PUBLIC_EDGE = (
    "id",
    "source",
    "target",
    "kind",
    "layer",
    "weight",
    "directed",
    "assertion_kind",
    "source_url",
    "valid_from",
    "valid_to",
)


def public_graph(graph: Mapping[str, Any]) -> dict[str, Any]:
    """Reduce an AnalyticalGraph to the fields the public Networks view may render.

    The graph is a second data surface beside ``records.jsonl``. It is not enough to allowlist
    record fields: upstream nodes and edges carry ``provenance`` (evidence ids, run ids), review
    state and internal properties. This projection keeps stable identity, labels, layer,
    endpoints and the one provenance field the view uses to match an edge to a public record —
    ``source_url`` — and drops the rest at every depth.
    """
    if str(graph.get("project_id") or "").casefold() != "ai26":
        raise ValueError("public graph must belong to AI26")
    nodes: list[dict[str, Any]] = []
    for node in graph.get("nodes") or []:
        if not isinstance(node, Mapping):
            continue
        kept = {key: node[key] for key in PUBLIC_NODE if node.get(key) not in (None, "", [], {})}
        if kept.get("id"):
            nodes.append(kept)
    edges: list[dict[str, Any]] = []
    for edge in graph.get("edges") or []:
        if not isinstance(edge, Mapping):
            continue
        kept = {key: edge[key] for key in PUBLIC_EDGE if edge.get(key) not in (None, "", [], {})}
        if not kept.get("id") or not kept.get("source") or not kept.get("target"):
            continue
        provenance = edge.get("provenance")
        source_url = ""
        if isinstance(provenance, Mapping):
            source_url = str(provenance.get("source_url") or "").strip()
        if not source_url:
            source_url = str(edge.get("source_url") or "").strip()
        if source_url:
            kept["source_url"] = source_url
        edges.append(kept)
    out: dict[str, Any] = {
        key: graph[key] for key in PUBLIC_GRAPH_META if graph.get(key) not in (None, "", [], {})
    }
    out["nodes"] = nodes
    out["edges"] = edges
    if graph.get("input_truncated") is True:
        out["input_truncated"] = True
    return out


#: Keys that must never appear anywhere in a public payload, at any depth. `prune_private` removes
#: them from the analysis section it knows about; this list is what an audit checks *after* pruning,
#: so a payload assembled by another path — a graph, a future field, a hand-built row — is held to
#: the same rule instead of to the pruner's coverage (issue #366, S7).
FORBIDDEN_ANYWHERE = frozenset(
    {
        "raw_capture",
        "ai26_attachment_archive",
        "ai26_archive_checked_at",
        "object_ref",
        "file_references",
        "media_references",
        "attachment_id",
        "provenance",
        "provenance_id",
        "review",
        "review_status",
        "reviewed_by",
        "reviewed_at",
        "evidence_id",
        "evidence_ids",
        "correction_note",
        "mongodb_uri",
        "s3_bucket",
        "access_key_id",
        "secret_access_key",
        "password",
        "api_key",
    }
)

#: Field names that are only private in the wrong place: `id` is fine as a graph node's identity,
#: but a bare `_id` is a database handle.
FORBIDDEN_WHEN_NESTED = frozenset({"_id"})


def prune_private(value: Any) -> Any:
    """Recursively drop internal identifiers, review state and evidence links from a nested value.

    Applied to the analysis section only. ``object_id``/``relation_id``/``evidence_ids`` tie a public
    reading back to a private evidence record, and ``review_status`` is a researcher's working state;
    neither belongs in a demo payload. Labels, descriptions, confidence and uncertainty stay, because
    without them the view has nothing to show.
    """
    if isinstance(value, dict):
        return {key: prune_private(item) for key, item in value.items() if key not in PRIVATE_KEYS}
    if isinstance(value, list):
        return [prune_private(item) for item in value]
    return value


# A second, fail-closed check on *emitted* payloads, not just the input allowlist.
# Graph nodes need structural IDs; record payloads must never include internal identifiers.
#: An evidence/provenance handle as the pipeline writes it — `ev:` or `prov:` followed by the hex
#: id — not the incidental substring `ev:` inside a longer word such as a title.
PRIVATE_ID_SIGNATURE = re.compile(r"(?:^|[^a-z0-9])(?:ev|prov):[0-9a-f]{6,}")

PUBLIC_PRIVATE_RECORD_KEYS = PRIVATE_KEYS | frozenset(
    {
        "raw_capture",
        "raw_metadata",
        "source_native_ids",
        "media_references",
        "provenance",
        "review",
        "review_state",
        "evidence",
        "model_runs",
        "plugin_results",
        "credentials",
        "password",
        "token",
        "authorization",
        "cookie",
        "endpoint",
    }
)
PUBLIC_PRIVATE_GRAPH_KEYS = frozenset(
    {
        "review_status",
        "review_state",
        "review",
        "provenance",
        "provenance_id",
        "evidence_ids",
        "evidence_id",
        "evidence",
        "object_id",
        "relation_id",
        "codebook_refs",
        "metadata",
        "raw_capture",
        "raw_metadata",
        "source_native_ids",
        "model_runs",
        "plugin_results",
        "credentials",
        "password",
        "token",
        "authorization",
        "cookie",
        "endpoint",
    }
)


def collect_public_violations(value: Any, *, graph: bool = False, location: str = "$") -> list[str]:
    """Collect private-field and connection-string violations without echoing private values."""
    forbidden = (
        (PUBLIC_PRIVATE_GRAPH_KEYS if graph else PUBLIC_PRIVATE_RECORD_KEYS)
        | FORBIDDEN_ANYWHERE
        | FORBIDDEN_WHEN_NESTED
    )
    problems: list[str] = []
    if isinstance(value, Mapping):
        for key, child in value.items():
            if not isinstance(key, str):
                problems.append(f"non-string public field at {location}")
                continue
            path = f"{location}.{key}"
            # The public Networks view uses only this exact edge provenance field.
            public_edge_url = (
                graph
                and key == "provenance"
                and location.startswith("$.edges[")
                and location.endswith("]")
                and isinstance(child, Mapping)
                and set(child) == {"source_url"}
                and isinstance(child["source_url"], str)
            )
            if key.casefold() in forbidden and not public_edge_url:
                problems.append(f"forbidden public field at {path}")
            if key.casefold() == "project_id" and str(child).strip().casefold() != "ai26":
                problems.append(f"non-AI26 project at {path}")
            problems.extend(collect_public_violations(child, graph=graph, location=path))
    elif isinstance(value, (list, tuple)):
        for index, child in enumerate(value):
            problems.extend(
                collect_public_violations(child, graph=graph, location=f"{location}[{index}]")
            )
    elif isinstance(value, str):
        lowered = value.casefold()
        if lowered.startswith(("mongodb://", "mongodb+srv://", "s3://", "redis://")):
            problems.append(f"connection string must not be published at {location}")
        # The identifier rule lives here, once, so the write path and the audit cannot drift apart.
        if PRIVATE_ID_SIGNATURE.search(lowered):
            problems.append(f"private evidence or provenance identifier at {location}")
    return problems


def audit_public_payload(value: Any, *, graph: bool = False, location: str = "$") -> None:
    """Reject any violations in the emitted public payload."""
    problems = collect_public_violations(value, graph=graph, location=location)
    if problems:
        raise ValueError("; ".join(problems[:10]))


def _public_object(value: Any) -> Any:
    """Reduce one nested discourse object to its public fields, then prune what is left."""
    if isinstance(value, dict):
        kept = {
            key: value[key] for key in ALLOWED_OBJECT if value.get(key) not in (None, "", [], {})
        }
        return prune_private(kept)
    if isinstance(value, list):
        return [_public_object(item) for item in value]
    return prune_private(value)


def _pick(source: Mapping[str, Any], keys: Sequence[str]) -> dict[str, Any]:
    """The allowlisted, non-empty subset of ``source``."""
    return {key: source[key] for key in keys if source.get(key) not in (None, "", [], {})}


def public_record(
    document: Mapping[str, Any],
    *,
    require_text: bool = True,
    platforms: Sequence[str] | None = None,
) -> dict[str, Any] | None:
    """Reduce one stored record to the public demo shape, or drop it.

    A record without ``source_url`` is not a record the dashboard can identify, so it is dropped
    rather than emitted with a made-up key. ``require_text=False`` is used for a full-corpus
    snapshot: an empty but identifiable collection record still belongs in the count, while the
    default keeps the test fixture and synthetic packaging behaviour unchanged.
    """
    nested = document.get("result")
    record: Mapping[str, Any] = nested if isinstance(nested, Mapping) else document
    # Issue #366: the scope lives on the stored record, not on the nested analysis envelope that
    # `record` points at. Reading only the nested copy rejected every real row — the strictness was
    # right, the path was wrong. Both are checked when both exist, and one must name AI26.
    scopes = {
        value
        for value in (
            document.get("project_id"),
            record.get("project_id") if isinstance(record, Mapping) else None,
        )
        if value not in (None, "")
    }
    if scopes != {"ai26"}:
        raise ValueError(
            f"non-AI26 or unknown project scope {sorted(scopes) or ['<none>']}: "
            "public export requires explicit AI26"
        )
    # Same shape rule as the scope check: the stored record carries the identity, the nested
    # envelope carries the content. Reading identity from the nested copy dropped every real row.
    raw_url = document.get("source_url") or (
        record.get("source_url") if isinstance(record, Mapping) else ""
    )
    source_url = str(raw_url or "").strip()
    if not source_url:
        return None
    source = record.get("source")
    content = record.get("content")
    analysis = record.get("analysis")
    source = source if isinstance(source, Mapping) else {}
    content = content if isinstance(content, Mapping) else {}
    analysis = analysis if isinstance(analysis, Mapping) else {}
    if platforms is not None:
        # A record with no platform is named "unknown" rather than "": that is what the manifest reports,
        # and it is the name an operator has to write explicitly to publish such a record.
        platform = str(source.get("platform") or "").strip().casefold() or "unknown"
        if platform not in {item.casefold() for item in platforms}:
            return None
    # A2 (#448, owner decision 2026-12-13): the public demo is by construction the
    # public-role-only artefact. Records that carry an arena are published with
    # public_identity="public_role_only" declared at export time; ordinary speakers
    # are anonymised (author) and their source URL de-identified below. An input
    # role/public_identity declaration is NOT required — production records never
    # carry one, which is why the older gate published nothing. The arena still
    # cannot establish permission to identify: it only routes the anonymisation.
    contexts = [document, record, source]
    for part in (document, record):
        origin = part.get("source")
        if isinstance(origin, Mapping):
            contexts.append(origin)
            if isinstance(origin.get("raw_metadata"), Mapping):
                contexts.append(origin["raw_metadata"])
        privacy = part.get("privacy")
        if isinstance(privacy, Mapping) and privacy.get("identity") == "withheld":
            return None

    def declarations(key: str) -> list:
        return [part[key] for part in contexts if key in part]

    relevance = declarations("relevance")
    if any(value != "relevant" for value in relevance):
        return None
    arenas = []
    for value in declarations("arenas") + declarations("arena"):
        values = value if isinstance(value, list) else str(value).split(" + ")
        for label in values:
            label = "elites" if label == "elite" else label
            if label not in ("elites", "grassroots", "parliamentary"):
                return None
            if label not in arenas:
                arenas.append(label)
    if not arenas or ("grassroots" in arenas and not relevance):
        return None
    source_out = _pick(source, ALLOWED_SOURCE)
    source_out.update(role="public", public_identity="public_role_only", arena=" + ".join(arenas))
    # ``public_identity="public_role_only"`` is a declaration, not an anonymiser: the storage
    # contract lets a record declare that only its public role may be shown, while the record
    # itself still carries the handle. Anonymise here, before the record leaves the private side,
    # and treat a mixed-arena speaker as private if any of their arenas is grassroots.
    ordinary = any(label not in PUBLIC_ROLE_ARENAS for label in arenas)
    if ordinary:
        for field in ("author", "author_fullname"):
            value = source_out.get(field)
            if isinstance(value, str) and value.strip():
                source_out[field] = pseudonymise(value)
        # #240: a preserved source_url is an identity for ordinary participants.
        source_url = pseudonymise(source_url)
    if relevance:
        source_out["relevance"] = "relevant"
    out: dict[str, Any] = {
        "schema_version": str(record.get("schema_version") or ""),
        "source_url": source_url,
        "project_id": "ai26",
        "source": source_out,
        "content": _pick(content, ALLOWED_CONTENT),
        # Nested objects are reduced one by one: the allowlist chooses which analysis sections are
        # public, and ``_public_object`` decides what inside them is.
        "analysis": {
            key: _public_object(value) for key, value in _pick(analysis, ALLOWED_ANALYSIS).items()
        },
    }
    if require_text and not out["content"].get("text") and not out["content"].get("title"):
        # A demo exists to show documents; a row with neither a title nor text renders as an empty
        # card and invites the reader to conclude the corpus is empty.
        return None
    return out


def _synthetic() -> list[dict[str, Any]]:
    """Three invented records that exercise every view without describing anyone real."""
    rows = [
        {
            "source_url": "https://example.invalid/demo/elite-1",
            "source": {
                "platform": "web",
                "author": "Synthetic lab",
                "created_at": "2026-11-01T09:00:00+00:00",
                "language": "en",
                "arena": "elites",
                "title": "Synthetic frontier-lab statement",
            },
            "content": {
                "title": "Synthetic frontier-lab statement",
                "text": "A synthetic statement about pacing, evaluation and deployment.",
                "language": "en",
            },
            "analysis": {
                "summary": "Synthetic summary for the public demo.",
                "formations": ["ai safety"],
                "signifiers": [{"object_id": "safety", "label": "safety"}],
                "topics": [{"topic_id": "t1", "label": "evaluation"}],
                "entities": [{"entity_id": "e1", "label": "Synthetic lab"}],
                "status": "ok",
            },
        },
        {
            "source_url": "https://example.invalid/demo/grassroots-1",
            "source": {
                "platform": "mastodon",
                "author": "Synthetic organiser",
                "created_at": "2026-11-02T12:30:00+00:00",
                "language": "en",
                "arena": "grassroots",
                "title": "Synthetic labour statement",
            },
            "content": {
                "title": "Synthetic labour statement",
                "text": "A synthetic statement about automation, consent and bargaining.",
                "language": "en",
            },
            "analysis": {
                "summary": "Synthetic summary for the public demo.",
                "formations": ["ai critical"],
                "signifiers": [{"object_id": "labour", "label": "labour"}],
                "entities": [{"entity_id": "e2", "label": "Synthetic union"}],
                "status": "ok",
            },
        },
        {
            "source_url": "https://example.invalid/demo/parliament-1",
            "source": {
                "platform": "rss",
                "author": "Synthetic committee",
                "created_at": "2026-11-03T08:15:00+00:00",
                "language": "en",
                "arena": "parliamentary",
                "title": "Synthetic committee release",
            },
            "content": {
                "title": "Synthetic committee release",
                "text": "A synthetic release about oversight, liability and public procurement.",
                "language": "en",
            },
            "analysis": {
                "summary": "Synthetic summary for the public demo.",
                "formations": ["ai safety"],
                "relations": [
                    {
                        "relation_id": "r1",
                        "source_ref": "e3",
                        "target_ref": "liability",
                        "relation_type": "articulation",
                    }
                ],
                "entities": [{"entity_id": "e3", "label": "Synthetic committee"}],
                "status": "ok",
            },
        },
    ]
    for row in rows:
        row["source"].update(role="public", public_identity="public_role_only", relevance="relevant")
        row.update({"schema_version": "1.0.0", "project_id": "ai26"})
    return [row for row in rows if row["source_url"]]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _revision() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def _timestamp(value: Any) -> datetime | None:
    """Parse an AI26 source timestamp without letting one malformed row set the as-of stamp."""
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        seconds = float(value) / 1000 if abs(float(value)) > 1e12 else float(value)
        try:
            return datetime.fromtimestamp(seconds, tz=UTC)
        except (OverflowError, OSError, ValueError):
            return None
    text = str(value or "").strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text)
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
    except ValueError:
        try:
            parsed = parsedate_to_datetime(text)
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
        except (TypeError, ValueError, OverflowError):
            return None


#: Stable order for round-robin selection, so a bounded export is reproducible as well as diverse.
_PLATFORM_ORDER = (
    "x",
    "bluesky",
    "mastodon",
    "rss",
    "web",
    "arxiv",
    "openalex",
    "podcast",
    "unknown",
)


def platform_of(record: Mapping[str, Any]) -> str:
    """The platform a stored record belongs to, as the demo groups it."""
    source = record.get("source") if isinstance(record.get("source"), Mapping) else {}
    value = str((source or {}).get("platform") or "").strip().casefold()
    return value or "unknown"


def balanced_selection(records: Sequence[Mapping[str, Any]], limit: int) -> list[Mapping[str, Any]]:
    """Pick ``limit`` records spread across platforms, deterministically (#360).

    ``--limit`` is a test cap, and a cap must not silently turn the AI26 demo into a news reader. An
    unsorted ``find().limit(n)`` returns whatever Mongo keeps first, which on this store was fifty RSS
    records and nothing else — a bundle that looked like the corpus and contained one platform.

    The rule is round-robin over a fixed platform order, so every platform present gets a turn before any
    gets a second one, and the same store produces the same sample.
    """
    if limit <= 0:
        return list(records)
    buckets: dict[str, list[Mapping[str, Any]]] = {}
    for record in records:
        buckets.setdefault(platform_of(record), []).append(record)
    order = [p for p in _PLATFORM_ORDER if p in buckets]
    order += sorted(p for p in buckets if p not in _PLATFORM_ORDER)
    picked: list[Mapping[str, Any]] = []
    while len(picked) < limit and any(buckets[p] for p in order):
        for platform in order:
            if buckets[platform] and len(picked) < limit:
                picked.append(buckets[platform].pop(0))
    return picked


# A public snapshot is reduced to a deliberately narrow JSON shape. Nested
# containers in source/content are not part of that contract.
def audit_public_record(row: Mapping[str, Any]) -> None:
    if row.get("project_id") != "ai26":
        raise ValueError("snapshot contains non-AI26 or unknown scope")
    allowed = {"schema_version", "source_url", "project_id", "source", "content", "analysis"}
    if set(row) != allowed:
        raise ValueError("unexpected public record fields")

    if public_record(row, require_text=False) is None:
        raise ValueError("record lacks an eligible public contribution role or arena")

    def scalar(value: Any) -> None:
        if not isinstance(value, (str, int, float, bool, type(None))):
            raise TypeError("unexpected nested public value")
        if isinstance(value, str):
            # One rule, one place: the same audit that a caller can run over a finished payload.
            problems = collect_public_violations(value)
            if problems:
                raise ValueError(problems[0])

    def analysis_value(value: Any) -> None:
        if isinstance(value, list):
            for item in value:
                analysis_value(item)
        elif isinstance(value, dict):
            if set(value) - set(ALLOWED_OBJECT):
                raise ValueError("unexpected private nested analysis key")
            for item in value.values():
                analysis_value(item)
        else:
            scalar(value)

    for name, keys in (
        ("source", ALLOWED_SOURCE),
        ("content", ALLOWED_CONTENT),
        ("analysis", ALLOWED_ANALYSIS),
    ):
        section = row[name]
        if not isinstance(section, dict) or set(section) - set(keys):
            raise ValueError("unexpected public section fields")
        for item in section.values():
            (analysis_value if name == "analysis" else scalar)(item)
    for name in ("schema_version", "source_url", "project_id"):
        scalar(row[name])


def write_bundle(
    records: Iterable[Mapping[str, Any]],
    output_dir: str | Path,
    *,
    as_of: str | None = None,
    graph: Mapping[str, Any] | None = None,
    source_label: str = "synthetic",
    include_empty: bool = False,
    analysis_rows: int = 0,
    platforms: Sequence[str] | None = None,
    bounded_limit: int = 0,
) -> dict[str, Any]:
    """Write ``records.jsonl``, optional ``graph.json``, ``manifest.json`` and ``README.md``."""
    target = Path(output_dir)
    kept: list[dict[str, Any]] = []
    dropped = 0
    for document in records:
        row = public_record(document, require_text=not include_empty, platforms=platforms)
        if row is None:
            dropped += 1
            continue
        audit_public_record(row)
        kept.append(row)
    if not kept:
        raise ValueError("no record survived the public allowlist; refusing to write an empty demo")

    # Issue #366 (S7): prune_private reduces a payload; this proves nothing survived. The audit
    # runs on the finished payload — every row and the graph — before a single byte is written, and
    # refuses the whole export rather than shipping a bundle that needs a human to notice a leak.
    leaks: list[str] = []
    for index, row in enumerate(kept):
        leaks.extend(collect_public_violations(row, location=f"records[{index}]"))
    if graph is not None:
        leaks.extend(collect_public_violations(graph, graph=True))
    if graph is not None and not leaks:
        raise ValueError("public graph requires role-reviewed node and edge provenance; export records only")
    if leaks:
        shown = "\n  ".join(leaks[:10])
        raise ValueError(
            f"public payload audit failed with {len(leaks)} violation(s); refusing to write the "
            f"bundle:\n  {shown}"
        )

    target.mkdir(parents=True, exist_ok=True)
    records_path = target / "records.jsonl"
    records_path.write_text(
        "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in kept),
        encoding="utf-8",
    )
    files = {"records.jsonl": _sha256(records_path)}
    if graph is not None:
        graph_path = target / "graph.json"
        graph_path.write_text(
            json.dumps(graph, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8"
        )
        files["graph.json"] = _sha256(graph_path)

    parsed_stamps = [
        stamp for row in kept if (stamp := _timestamp(row["source"].get("created_at"))) is not None
    ]
    now = datetime.now(UTC)
    recent = [stamp for stamp in parsed_stamps if stamp <= now + timedelta(days=1)]
    # Issue #439: the one-day grace window keeps clock-skewed and slightly-ahead publication dates in
    # the sample, but the newest of them must not be advertised as the moment the data is "as of".
    # A visitor cannot tell a future label apart from a stale bundle, and the label is the only
    # freshness signal the public page has. Clamp it to ``now`` and say in the manifest that the
    # clamp happened, so the advertised as-of never claims a collection moment that has not arrived.
    newest = max(recent or parsed_stamps) if parsed_stamps else None
    clamped_as_of = bool(not as_of and newest is not None and newest > now)
    data_as_of = as_of or (
        min(newest, now).astimezone(UTC).isoformat() if newest is not None else ""
    )
    manifest = {
        "bundle_version": 1,
        "generated_at": datetime.now(UTC).isoformat(),
        "data_as_of": data_as_of,
        "data_as_of_clamped": clamped_as_of,
        "source": source_label,
        "code_revision": _revision(),
        "records": len(kept),
        "analysis_results": int(analysis_rows),
        "dropped_records": dropped,
        "platforms": sorted({str(row["source"].get("platform") or "unknown") for row in kept}),
        "platforms_requested": sorted(platforms) if platforms is not None else "all declared",
        "arenas": sorted({str(row["source"].get("arena") or "unknown") for row in kept}),
        # #360: a capped bundle is a test artifact, and the manifest says so. Without this, "platforms:
        # [rss]" reads as a policy decision about what the study may publish rather than as the shape of
        # whatever the store happened to return first.
        "bounded_limit": int(bounded_limit) if bounded_limit else None,
        "is_full_corpus": not bounded_limit,
        "platform_policy": (
            "All AI26 platforms present in the store are in scope for the public demo. "
            "The exporter excludes none of them; a bounded bundle is a test artifact."
            if platforms is None
            else "Only explicitly approved record platforms are in scope. A bounded bundle is a test artifact."
        ),
        "files": files,
    }
    (target / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (target / "README.md").write_text(_readme(manifest), encoding="utf-8")
    return manifest


def _scope_text(scope: Any) -> str:
    """How the recorded platform scope reads to a person reading the bundle."""
    if scope in (None, "", "all declared"):
        return "every platform present in the source store"
    return ", ".join(str(item) for item in scope)


def _readme(manifest: Mapping[str, Any]) -> str:
    return (
        "# AI26 dashboard demo bundle\n\n"
        f"- source: {manifest['source']}\n"
        f"- records: {manifest['records']} (dropped {manifest['dropped_records']})\n"
        f"- data as of: {manifest['data_as_of'] or 'not recorded'}\n"
        f"- generated: {manifest['generated_at']} from code revision {manifest['code_revision']}\n"
        f"- platforms: {', '.join(manifest['platforms'])}\n"
        f"- platform scope requested: {_scope_text(manifest.get('platforms_requested'))}\n"
        f"- arenas: {', '.join(manifest['arenas'])}\n\n"
        "Run a copy of the dashboard against this directory with:\n\n"
        "```bash\n"
        "export LACLAUGPT_VIS_DEMO_MODE=1\n"
        "export LACLAUGPT_VIS_DEMO_BUNDLE=/srv/ai26-demo/current/records.jsonl\n"
        "export LACLAUGPT_VIS_DEMO_GRAPH=/srv/ai26-demo/current/graph.json   # if present\n"
        "export LACLAUGPT_VIS_DEMO_AS_OF='<the data-as-of value above>'\n"
        "streamlit run src/laclaugpt_visualization/ai26_dashboard.py --server.port 8504\n"
        "```\n\n"
        "This bundle contains only the allowlisted fields the public views render. It holds no raw\n"
        "capture payloads, provenance internals, review state, native ids, credentials, endpoints or\n"
        "media references. Verify a copy against `manifest.json` (sha256 per file) before serving it.\n\n"
        "## Scope of the platform list\n\n"
        f"{manifest['platform_policy']}\n"
        "A bundle with `is_full_corpus: false` is a **test artifact**, not the publication scope.\n"
        "Check the requested scope against the observed platforms before comparing bundles.\n"
    )


def _mongo_target_from_env() -> tuple[str, str] | None:
    """Return the AI26 store target, or ``None`` when the environment names neither family.

    Accept either complete variable family. Refuse partial families and conflicting values;
    silently choosing a precedence can export a different store while producing valid hashes.
    Error messages intentionally disclose variable names, not URIs or credentials.
    """
    legacy = (
        os.environ.get("LACLAUGPT_MONGODB_URI", "").strip(),
        os.environ.get("LACLAUGPT_MONGODB_DATABASE", "").strip(),
    )
    dashboard = (
        os.environ.get("LACLAUGPT_VIS_MONGODB_URI", "").strip(),
        os.environ.get("LACLAUGPT_VIS_MONGODB_DATABASE", "").strip(),
    )
    if any(legacy) and not all(legacy):
        raise ValueError("incomplete LACLAUGPT_MONGODB_URI / _DATABASE pair")
    if any(dashboard) and not all(dashboard):
        raise ValueError("incomplete LACLAUGPT_VIS_MONGODB_URI / _DATABASE pair")
    if all(legacy) and all(dashboard) and legacy != dashboard:
        raise ValueError("conflicting LACLAUGPT and LACLAUGPT_VIS MongoDB targets")
    if all(legacy):
        return legacy
    if all(dashboard):
        return dashboard
    return None


def validate_export_scope(database: str) -> None:
    """Require a separately declared target and exact collection allowlist."""
    if os.environ.get("AI26_EXPORT_PROJECT") != "ai26":
        raise ValueError("AI26_EXPORT_PROJECT must explicitly be ai26")
    if os.environ.get("AI26_EXPORT_DATABASE") != database:
        raise ValueError("AI26_EXPORT_DATABASE must match the configured database")
    collections = set(os.environ.get("AI26_EXPORT_COLLECTIONS", "").split(","))
    if collections != {"ai26__records", "ai26__analysis_results"}:
        raise ValueError("AI26_EXPORT_COLLECTIONS must declare the exact AI26 record collections")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, help="directory to write the bundle into")
    parser.add_argument("--synthetic", action="store_true", help="write the invented demo dataset")
    parser.add_argument("--from-mongo", action="store_true", help="read the private AI26 store")
    parser.add_argument(
        "--approve-scope",
        action="store_true",
        help="the study owner approved this exact data scope for public release",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="test-only cap; a public AI26 export must be uncapped (0)",
    )
    parser.add_argument(
        "--platforms",
        default=",".join(DEFAULT_PLATFORMS),
        help=(
            "comma-separated platforms the bundle may carry (default: "
            + ",".join(DEFAULT_PLATFORMS)
            + "). Name 'unknown' explicitly to include unidentified records."
        ),
    )
    parser.add_argument("--graph", help="AnalyticalGraph JSON to include (optional)")
    parser.add_argument(
        "--graph-from-mongo",
        action="store_true",
        help="export the full AI26 kg_meta/kg_nodes/kg_edges graph (requires --from-mongo)",
    )
    parser.add_argument("--as-of", default="", help="data-as-of timestamp to record")
    args = parser.parse_args(argv)

    if args.from_mongo and not args.approve_scope:
        parser.error(
            "--from-mongo requires --approve-scope: public data scope is an owner decision"
        )
    if args.from_mongo and args.limit:
        parser.error(
            "--limit is not allowed for a public AI26 snapshot: a capped export can select one "
            "platform only. Omit it to export the full approved scope."
        )
    if args.graph and args.graph_from_mongo:
        parser.error("choose --graph or --graph-from-mongo, not both")
    scope = tuple(item.strip().casefold() for item in args.platforms.split(",") if item.strip())
    if not scope:
        parser.error("--platforms may not be empty; name at least one platform")
    if not args.from_mongo:
        manifest = write_bundle(
            _synthetic(), args.output, as_of=args.as_of or "synthetic", platforms=scope
        )
        print(json.dumps(manifest, indent=2, sort_keys=True))
        return 0

    try:
        target = _mongo_target_from_env()
        if target:
            validate_export_scope(target[1])
    except ValueError as exc:
        parser.error(str(exc))
    if args.graph or args.graph_from_mongo:
        parser.error("real graph export is held until isolated AI26 graph provenance is verified")
    if target is None:
        parser.error(
            "LACLAUGPT_MONGODB_URI / _DATABASE are required "
            "(or the dashboard's LACLAUGPT_VIS_MONGODB_URI / _DATABASE)"
        )
    uri, database = target
    from pymongo import MongoClient

    with MongoClient(uri, serverSelectionTimeoutMS=8000) as client:
        db = client[database]
        graph = None
        if args.graph:
            graph = json.loads(Path(args.graph).read_text(encoding="utf-8"))
        elif args.graph_from_mongo:
            meta = collection(db, "graph_meta").find_one({"project_id": "ai26"}, {"_id": 0})
            if meta is None:
                parser.error("AI26 kg_meta is missing; cannot export the graph")
            nodes = list(collection(db, "graph_nodes").find({"project_id": "ai26"}, {"_id": 0}))
            edges = list(collection(db, "graph_edges").find({"project_id": "ai26"}, {"_id": 0}))
            graph = {**meta, "nodes": nodes, "edges": edges}

        query = {"project_id": "ai26"}
        # The private sections never leave the store, not even into a Python dict. Named so the bounded
        # per-platform read below scans exactly the same fields as the full pass (#360).
        projection = {
            "_id": 0,
            "raw_capture": 0,
            "provenance": 0,
            "intermediate": 0,
            "evidence": 0,
            "human_readable": 0,
            "legacy": 0,
        }
        records_cursor = collection(db, "records").find(query, projection)
        if args.limit and args.limit > 0:
            # A bounded export is a test aid, and a test aid must still look like the corpus (#360).
            # A contiguous window is not good enough: sorting by `source_url` puts every `did:plc:` handle
            # first, so the window itself becomes one platform before balancing even starts. Read a slice
            # per platform present, then take a round-robin sample across them.
            cap = int(args.limit)
            present = sorted(
                {str(p or "") for p in collection(db, "records").distinct("source.platform", query)}
            )
            per_platform = max(cap // max(len(present), 1) + 1, 1)
            window: list[Mapping[str, Any]] = []
            for platform in present:
                platform_query = {**query, "source.platform": platform} if platform else query
                window.extend(
                    collection(db, "records")
                    .find(platform_query, projection)
                    .sort("source_url", 1)
                    .limit(per_platform)
                )
            records_cursor = balanced_selection(window, cap)
        # #757: a result row is not a document. A re-analysis is appended under a new idempotency
        # key, so reading raw rows published a bundle whose "analysis_results" count was 28% high
        # on the live store and whose join kept whichever duplicate happened to be visited last.
        # Select the current result per source before projecting it for the public side.
        selected_analyses = select_current_results(
            collection(db, "analyses"),
            project_id="ai26",
            limit=args.limit if args.limit and args.limit > 0 else None,
            projection={"result": 1, "source_url": 1, "project_id": 1},
        )

        # Keep only the public projection of each analysis, keyed by source identity.
        analyses_by_url: dict[str, dict[str, Any]] = {}
        for analysis in selected_analyses:
            row = public_record(analysis, require_text=False)
            if row is None:
                continue
            analyses_by_url[row["source_url"]] = row
        # One current result per document, so this is a document count, not a row count.
        analysis_count = len(analyses_by_url)

        def export_rows() -> Iterable[Mapping[str, Any]]:
            seen: set[str] = set()
            for record in records_cursor:
                if record.get("source_url"):
                    seen.add(str(record["source_url"]))
                row = public_record(record, require_text=False)
                if row is None:
                    continue
                seen.add(row["source_url"])
                analysis = analyses_by_url.get(row["source_url"])
                if analysis is not None:
                    row["analysis"] = analysis.get("analysis", {})
                yield row
            # A stored analysis can outlive a bounded record window; it is still part of the
            # approved full AI26 export. It is emitted once, with its own public projection.
            # A stored analysis can outlive a bounded record window, but a cap must mean one number.
            # A `--limit 50` export that reports 99 records is a cap nobody can reason about, so a
            # bounded (test) bundle carries exactly the records selected and no orphan analyses.
            if args.limit:
                return
            for url, analysis in analyses_by_url.items():
                if url != "" and url not in seen:
                    yield analysis

        manifest = write_bundle(
            export_rows(),
            args.output,
            as_of=args.as_of,
            graph=graph,
            source_label="approved AI26 export",
            include_empty=True,
            analysis_rows=analysis_count,
            platforms=scope,
            bounded_limit=int(args.limit or 0),
        )
    print(json.dumps(manifest, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
