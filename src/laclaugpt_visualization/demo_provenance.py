"""What a public demo copy is actually showing (issue #97).

The page of a demo copy is the only place a visitor can learn which export they are reading, so
the answer has to come from the bundle itself. ``scripts/export_ai26_demo_bundle.py`` writes a
``manifest.json`` beside ``records.jsonl``; that file is the export's own statement of its data
date, record count, dropped records and platform coverage.

An operator-supplied ``LACLAUGPT_VIS_DEMO_AS_OF`` is not evidence of anything: nothing stops it
from outliving the bundle it describes, and on laclaugpt.site it was empty while the bundle had a
perfectly good date recorded. The page therefore reports the manifest and only warns about the
environment variable when the two disagree.

Nothing here reads the records, opens a network service or decides anything about the research; it
formats provenance for display and names the cases in which a bundle must not be presented as
current research.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

MANIFEST = "manifest.json"
RECORDS = "records.jsonl"

#: An ISO-8601 instant, the only shape a bundle's dates are allowed to have on the page.
_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:\d{2})?$")


#: ``data_as_of`` values an exporter uses for data that was never collected anywhere.
_SYNTHETIC_AS_OF = frozenset({"synthetic", "test", "unknown", "none"})


def records_file(bundle: Path | None, default_dir: Path) -> Path:
    """The records file a demo process will read.

    The configured path may name the bundle directory (the sanitised environment example does) or
    the file inside it (the systemd unit does), and an operator should not have to know which one
    this code wants. A directory without ``records.jsonl`` is still a missing bundle.
    """
    if bundle is None:
        return default_dir / RECORDS
    configured = Path(bundle)
    return configured / RECORDS if configured.is_dir() else configured


@dataclass(frozen=True)
class BundleProvenance:
    """The facts a bundle records about itself."""

    bundle: Path
    manifest_present: bool = False
    manifest_error: str = ""
    records: int | None = None
    data_as_of: str = ""
    generated_at: str = ""
    code_revision: str = ""
    dropped_records: int | None = None
    is_full_corpus: bool | None = None
    platforms: tuple[str, ...] = ()
    platforms_requested: tuple[str, ...] = ()

    @property
    def name(self) -> str:
        """The bundle directory name, or the records file's parent for a bare file path."""
        return self.bundle.parent.name if self.bundle.name == RECORDS else self.bundle.name

    @property
    def is_test_artifact(self) -> bool:
        """True when the manifest says this bundle is not the publication scope.

        Two independent signals count, because either one alone has been wrong in practice: a
        bounded export sets ``is_full_corpus`` false, and a synthetic fixture claims a full corpus
        while recording an as-of date that means "nowhere".
        """
        if self.is_full_corpus is False:
            return True
        return self.data_as_of.strip().casefold() in _SYNTHETIC_AS_OF

    @property
    def missing_platforms(self) -> tuple[str, ...]:
        """Platforms the export asked for and did not carry."""
        if not self.platforms_requested:
            return ()
        present = {name.casefold() for name in self.platforms}
        return tuple(
            name for name in self.platforms_requested if name.casefold() not in present
        )


def read_bundle_provenance(bundle: Path) -> BundleProvenance:
    """Read ``manifest.json`` from a bundle, tolerantly.

    A missing or malformed manifest is reported, never raised: the demo still has records to show,
    and the honest response to an unexplained bundle is a visible warning, not a blank page.
    """
    manifest_path = bundle.parent / MANIFEST if bundle.name == RECORDS else bundle / MANIFEST
    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return BundleProvenance(bundle=bundle, manifest_error="missing")
    except (OSError, ValueError) as exc:
        return BundleProvenance(bundle=bundle, manifest_error=type(exc).__name__)
    if not isinstance(payload, dict):
        return BundleProvenance(bundle=bundle, manifest_error="not an object")
    return BundleProvenance(
        bundle=bundle,
        manifest_present=True,
        records=_as_int(payload.get("records")),
        data_as_of=str(payload.get("data_as_of") or ""),
        generated_at=str(payload.get("generated_at") or ""),
        code_revision=str(payload.get("code_revision") or ""),
        dropped_records=_as_int(payload.get("dropped_records")),
        is_full_corpus=_as_bool(payload.get("is_full_corpus")),
        platforms=_as_names(payload.get("platforms")),
        platforms_requested=_as_names(payload.get("platforms_requested")),
    )


def provenance_line(provenance: BundleProvenance, loaded: int | None = None) -> str:
    """One line of provenance for the page header or footer.

    Only ``str`` and ``int`` values taken from the manifest reach the caller, so the line is safe to
    pass to Streamlit's plain-text caption and never to an HTML block.
    """
    parts = [f"bundle {provenance.name}"]
    if loaded is not None:
        parts.append(f"{loaded:,} records loaded".replace(",", " "))
    elif provenance.records is not None:
        parts.append(f"{provenance.records:,} records".replace(",", " "))
    as_of = _stamp(provenance.data_as_of)
    parts.append(f"data as of {as_of}" if as_of else "data as of not recorded")
    generated = _stamp(provenance.generated_at)
    if generated:
        parts.append(f"exported {generated}")
    if provenance.code_revision:
        parts.append(f"exported from {provenance.code_revision[:12]}")
    return " · ".join(parts)


def provenance_warnings(
    provenance: BundleProvenance,
    *,
    loaded: int | None = None,
    declared_as_of: str = "",
) -> list[str]:
    """Everything about this bundle that a visitor should not have to infer."""
    warnings: list[str] = []
    if not provenance.manifest_present:
        detail = (
            "has no manifest.json, so its provenance cannot be checked"
            if provenance.manifest_error == "missing"
            else f"has a manifest that cannot be read ({provenance.manifest_error})"
        )
        warnings.append(f"This bundle {detail}.")
    if provenance.is_test_artifact:
        warnings.append(
            "This bundle is a test artifact, not the publication scope: do not cite these figures "
            "as AI26 research data."
        )
    missing = provenance.missing_platforms
    if missing:
        warnings.append(
            f"The export requested {len(provenance.platforms_requested)} platforms and delivered "
            f"{len(provenance.platforms)}; missing {', '.join(missing)}."
        )
    if provenance.dropped_records:
        warnings.append(
            f"{provenance.dropped_records:,} records were dropped while the bundle was written."
            .replace(",", " ")
        )
    if loaded is not None and provenance.records is not None and loaded != provenance.records:
        warnings.append(
            f"The bundle carries {loaded:,} records but its manifest claims "
            f"{provenance.records:,}; the file and the manifest disagree."
            .replace(",", " ")
        )
    declared = _stamp(declared_as_of)
    recorded = _stamp(provenance.data_as_of)
    if declared and recorded and declared != recorded:
        warnings.append(
            f"The operator declared data as of {declared} but this bundle records "
            f"{recorded}. The bundle is the authority."
        )
    return warnings


def _stamp(value: str) -> str:
    """Shorten an ISO instant to minutes, or return nothing if it is not one.

    A manifest is data from outside this process. Only a value that looks like an instant is
    allowed onto the page, so a stray string cannot carry markup or a misleading claim into the
    caption that renders it.
    """
    text = value.strip()
    if not _ISO.match(text):
        return ""
    text = text.replace("+00:00", "Z")
    return text[:16] + "Z" if text[16] == ":" else text


def _as_int(value: object) -> int | None:
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def _as_bool(value: object) -> bool | None:
    return value if isinstance(value, bool) else None


def _as_names(value: object) -> tuple[str, ...]:
    if not isinstance(value, list):
        return ()
    return tuple(str(item) for item in value if isinstance(item, str) and item.strip())
