"""Private-surface policy for the admin profile (#385): a flag alone never authorises a surface."""

from __future__ import annotations

from laclaugpt_visualization.admin_profile import ADMIN_MODE_ENV
from laclaugpt_visualization.surface_policy import SURFACES, describe, resolve_surfaces

ALL_FLAGS = {
    "LACLAUGPT_VIS_RESEARCH_ASSISTANT_ENABLED": "1",
    "LACLAUGPT_VIS_FIELD_REPORTS_ENABLED": "1",
    "LACLAUGPT_VIS_LOGS_ENABLED": "1",
    "LACLAUGPT_VIS_INTERNAL_IDS": "1",
    ADMIN_MODE_ENV: "1",
}


def test_the_public_demo_renders_no_private_surface_even_with_every_flag_set() -> None:
    policy = resolve_surfaces(demo_mode=True, admin_profile_validated=True, environ=ALL_FLAGS)
    assert policy.allowed == ()
    assert {name for name, _ in policy.refused} == set(SURFACES)
    assert all(reason for _, reason in policy.refused)
    for surface in SURFACES:
        assert not policy.allows(surface)


def test_a_research_deployment_gets_only_what_it_opted_into() -> None:
    policy = resolve_surfaces(
        demo_mode=False,
        admin_profile_validated=False,
        environ={"LACLAUGPT_VIS_RESEARCH_ASSISTANT_ENABLED": "yes"},
    )
    assert policy.allowed == ("research_chat",)
    assert not policy.allows("admin_controls")
    assert "validated private admin profile" in policy.reason("admin_controls")
    assert "not opted in" in policy.reason("logs")


def test_admin_controls_need_both_the_flag_and_a_validated_profile() -> None:
    claimed_only = resolve_surfaces(
        demo_mode=False, admin_profile_validated=False, environ={ADMIN_MODE_ENV: "1"}
    )
    assert not claimed_only.allows("admin_controls")

    validated = resolve_surfaces(
        demo_mode=False, admin_profile_validated=True, environ={ADMIN_MODE_ENV: "1"}
    )
    assert validated.allows("admin_controls")


def test_flags_that_are_present_but_false_do_not_count() -> None:
    policy = resolve_surfaces(
        demo_mode=False,
        admin_profile_validated=False,
        environ={
            "LACLAUGPT_VIS_RESEARCH_ASSISTANT_ENABLED": "0",
            "LACLAUGPT_VIS_LOGS_ENABLED": "false",
            "LACLAUGPT_VIS_INTERNAL_IDS": "",
            "LACLAUGPT_VIS_FIELD_REPORTS_ENABLED": "off",
        },
    )
    assert policy.allowed == ()


def test_truthy_spellings_are_accepted_and_normalised() -> None:
    for value in ("1", "true", "TRUE", " yes "):
        policy = resolve_surfaces(
            demo_mode=False,
            admin_profile_validated=False,
            environ={"LACLAUGPT_VIS_INTERNAL_IDS": value},
        )
        assert policy.allows("internal_identifiers"), value


def test_the_description_names_what_is_shown_and_nothing_secret() -> None:
    policy = resolve_surfaces(
        demo_mode=False,
        admin_profile_validated=False,
        environ={"LACLAUGPT_VIS_RESEARCH_ASSISTANT_ENABLED": "1"},
    )
    line = describe(policy)
    assert line == "private surfaces: research_chat"
    assert describe(
        resolve_surfaces(demo_mode=True, admin_profile_validated=False, environ={})
    ) == ("private surfaces: none")
