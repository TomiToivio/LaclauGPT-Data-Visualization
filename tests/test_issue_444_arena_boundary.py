"""Arena labels and the fail-closed publication boundary (#444, parent #214).

Five synthetic cases are required by the issue: ordinary citizen, official group account, overlap,
unknown, and irrelevant. They are written here as *records* rather than as prose so the boundary is
executable — the same six fixtures the umbrella gate checks, expressed at the rendering layer this
repository owns.

The rule under test is asymmetric on purpose: a public view may lose a handle, a URL and a quotation,
and must never lose them by accident in the other direction.
"""

from __future__ import annotations

from laclaugpt_visualization.arena_contract import (
    UNKNOWN_ARENA,
    arena_set,
    dimensions,
    display_labels,
    normalise_arena,
    privacy_reason,
    public_projection,
)


def _post(arena: str | list[str] | None, **extra) -> dict:
    record: dict = {
        "document_id": "d1",
        "source_url": "https://example.invalid/p/1",
        "source_author": "@ordinary_person",
        "content_title": "A post about AI",
        "text": "The datacentre is taking our water.",
        "source": {"platform": "x", "arena": arena},
    }
    record.update(extra)
    return record


def test_ordinary_citizen_is_withheld() -> None:
    """Case 1: an ordinary participant in grassroots discourse loses identity in a public view."""
    record = _post("grassroots")
    assert privacy_reason(record) == "grassroots_participant"
    projected = public_projection(record)
    for field in ("source_url", "source_author", "content_title", "text", "source"):
        assert field not in projected, f"{field} must not survive the public boundary"
    assert projected["withheld"] == "grassroots_participant"
    assert projected["arena"] == ["grassroots"]
    assert projected["arena_labels"] == ["Grassroots"]


def test_official_group_account_keeps_identity_only_with_evidence() -> None:
    """Case 2: an organisation's official account is not automatically public, and not automatically hidden."""
    unproven = _post("grassroots")
    assert privacy_reason(unproven) == "grassroots_participant"

    evidenced = _post("grassroots", public_role_evidence=True)
    assert privacy_reason(evidenced) is None
    projected = public_projection(evidenced)
    assert projected["source_author"] == "@ordinary_person"
    assert projected["withheld"] is None


def test_overlapping_roles_render_as_a_contextual_list() -> None:
    """Case 3: a researcher at a hearing is both arenas; the display shows both, not a chosen one."""
    record = _post(["parliamentary", "elites"])
    assert arena_set(record) == ("elites", "parliamentary")
    assert display_labels(record) == ["Elites", "Parliamentary"]
    assert privacy_reason(record) is None


def test_unknown_arena_stays_unknown_and_is_treated_as_restricted() -> None:
    """Case 4: a missing or unrecognised arena is counted separately and does not become safe by default."""
    assert arena_set(_post(None)) == (UNKNOWN_ARENA,)
    assert normalise_arena("think-tank") == UNKNOWN_ARENA
    bare = _post(None)
    assert privacy_reason(bare) == "unknown_arena"
    assert public_projection(bare)["withheld"] == "unknown_arena"
    # Even with a public-role flag, the arena label itself is never invented.
    assert public_projection(_post(None, public_role_evidence=True))["arena"] == [UNKNOWN_ARENA]


def test_irrelevant_record_is_not_relabelled() -> None:
    """Case 5: relevance is its own dimension; an excluded record keeps its arena and gains no ideology."""
    record = _post("grassroots", ai_relevance="excluded", formation=None, ideology=None)
    projected = public_projection(record)
    assert projected["ai_relevance"] == "excluded"
    assert projected["arena"] == ["grassroots"]
    # The keys may exist with no value; what must not happen is an ideology or a formation being
    # *assigned* from an arena or a hashtag.
    assert projected.get("ideology") is None
    assert projected.get("formation") is None


def test_dimensions_are_never_inferred_from_one_another() -> None:
    """A Finnish parliamentary record carries five separate facts, each of which needs its own evidence."""
    record = {
        "arena": "parliamentary",
        "language": "fi",
        "geography": "FI",
        "actor_type": "politician",
        "ai_relevance": "relevant",
    }
    dims = dimensions(record)
    assert dims == {
        "arena": ["parliamentary"],
        "geography": "FI",
        "language": "fi",
        "actor_type": "politician",
        "ai_relevance": "relevant",
    }
    # Missing dimensions stay missing; the arena does not stand in for them.
    bare = dimensions({"arena": "elites"})
    assert bare["language"] is None and bare["geography"] is None
    assert bare["actor_type"] is None and bare["ai_relevance"] is None


def test_legacy_singular_arena_renders_under_the_canonical_label() -> None:
    """The contract declares `elite` as an alias of `elites`; a legacy record must not become unknown."""
    assert arena_set(_post("elite")) == ("elites",)
    assert display_labels(_post("elite")) == ["Elites"]


def test_public_projection_removes_quotations_because_they_reidentify() -> None:
    """A searchable quotation is a re-identification route, so it is identifying here."""
    record = _post("grassroots", quote="a distinctive sentence", excerpt="another one")
    projected = public_projection(record)
    assert "quote" not in projected and "excerpt" not in projected
