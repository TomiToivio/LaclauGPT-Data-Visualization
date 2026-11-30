"""Public-snapshot exclusion for archived AI26 attachments (Data-Collection #539, item 1).

The public demo is allowlist-based: `public_demo_frame` keeps only `PUBLIC_FIELDS`, and the docstring is
explicit that anything absent is private by default. That is the right shape for media — a new field cannot
leak by being added to the research frame — but it is a property nobody had asserted, so this file asserts it
for the fields an archive worker would add.
"""

from __future__ import annotations

import pandas as pd

from laclaugpt_visualization.ai26_dashboard import PUBLIC_FIELDS, public_demo_frame

#: Names that belong to the attachment archive and must never reach a published copy: the object key, the
#: checksum, the local path and the analysis state are all internal identifiers.
ARCHIVE_FIELDS = (
    "media_references",
    "attachments",
    "attachment_urls",
    "object_key",
    "s3_key",
    "allas_key",
    "sha256",
    "content_sha256",
    "analysis_state",
    "raw_capture_pending",
    "archive_status",
)


def test_no_archive_field_is_in_the_public_allowlist() -> None:
    leaked = sorted(set(PUBLIC_FIELDS) & set(ARCHIVE_FIELDS))
    assert leaked == [], f"archive fields must stay private, found in PUBLIC_FIELDS: {leaked}"


def test_the_allowlist_itself_contains_no_media_or_storage_field() -> None:
    suspicious = [field for field in PUBLIC_FIELDS if any(
        token in field.casefold() for token in ("media", "attach", "object", "s3", "allas", "sha256", "archive")
    )]
    assert suspicious == [], f"a storage/media field entered the public allowlist: {suspicious}"


def test_a_frame_carrying_archived_media_publishes_none_of_it() -> None:
    frame = pd.DataFrame(
        [
            {
                "source_url": "https://example.org/statement",
                "source_text": "A published statement.",
                "summary": "A published summary.",
                "media_references": [{"object_key": "videos/x/abc.mp4", "sha256": "deadbeef"}],
                "attachments": ["abc.mp4"],
                "object_key": "videos/x/abc.mp4",
                "sha256": "deadbeef",
                "analysis_state": "deferred",
            }
        ]
    )
    published = public_demo_frame(frame)
    assert list(published.columns) == [column for column in PUBLIC_FIELDS if column in frame.columns]
    for field in ARCHIVE_FIELDS:
        assert field not in published.columns, f"{field} reached the public frame"
    # And the private values are not hiding in the remaining columns either.
    assert "deadbeef" not in published.to_json()
    assert "videos/x/abc.mp4" not in published.to_json()


def test_an_empty_archive_column_does_not_widen_the_allowlist() -> None:
    frame = pd.DataFrame([{"source_url": "https://example.org/x", "media_references": None}])
    assert "media_references" not in public_demo_frame(frame).columns
