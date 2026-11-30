"""Which private surfaces a deployment may render (#385).

``admin_profile`` answers "may this process be the private admin dashboard at all". This module answers
the next question, per surface: *may this page render the chat, the admin controls, the field reports,
the logs, the internal identifiers?* Splitting the two keeps the startup gate small and makes the
"configuration mistake" case testable on its own — an environment flag alone never authorises a surface,
and the public demo never renders one, whatever the flags say.

The rule that matters most is the demo one: ``demo_mode`` refuses every private surface outright, even
when its opt-in flag is set. A copied demo with a stray ``LACLAUGPT_VIS_*`` variable is exactly the
mistake this module exists to make impossible, so it is refused by policy rather than by remembering to
check ``demo_mode`` at each call site.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field

from .admin_profile import ADMIN_MODE_ENV

#: Every surface whose visibility is a privacy decision, not a layout decision.
SURFACES: tuple[str, ...] = (
    "research_chat",
    "admin_controls",
    "field_reports",
    "logs",
    "internal_identifiers",
)

#: The opt-in variable each surface needs. ``admin_controls`` is gated by the admin profile itself, so
#: it has no separate flag: being in admin mode *is* the flag, and it must have been validated.
_SURFACE_FLAGS: Mapping[str, str] = {
    "research_chat": "LACLAUGPT_VIS_RESEARCH_ASSISTANT_ENABLED",
    "field_reports": "LACLAUGPT_VIS_FIELD_REPORTS_ENABLED",
    "logs": "LACLAUGPT_VIS_LOGS_ENABLED",
    "internal_identifiers": "LACLAUGPT_VIS_INTERNAL_IDS",
}

_TRUTHY = {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class SurfacePolicy:
    """What may render, and why the rest may not. Contains no secret and no credential."""

    allowed: tuple[str, ...] = field(default_factory=tuple)
    refused: tuple[tuple[str, str], ...] = field(default_factory=tuple)

    def allows(self, surface: str) -> bool:
        return surface in self.allowed

    def reason(self, surface: str) -> str:
        return next((why for name, why in self.refused if name == surface), "")


def _enabled(source: Mapping[str, str], name: str) -> bool:
    return str(source.get(name, "")).strip().casefold() in _TRUTHY


def resolve_surfaces(
    *,
    demo_mode: bool,
    admin_profile_validated: bool,
    environ: Mapping[str, str] | None = None,
) -> SurfacePolicy:
    """Decide every private surface for this process.

    ``admin_profile_validated`` is the result of ``admin_profile.validate_admin_profile`` — not the raw
    flag — so a process that merely *claims* admin mode cannot unlock the control surface.
    """
    source = os.environ if environ is None else environ
    allowed: list[str] = []
    refused: list[tuple[str, str]] = []

    if demo_mode:
        # The public demo renders the approved bundle and nothing else. Not "unless configured":
        # a demo is a publication artefact, and a private surface inside a published copy is a leak
        # whether or not someone ticked the box.
        return SurfacePolicy(
            refused=tuple(
                (surface, "the public demo never renders private surfaces") for surface in SURFACES
            )
        )

    for surface in SURFACES:
        if surface == "admin_controls":
            if admin_profile_validated and _enabled(source, ADMIN_MODE_ENV):
                allowed.append(surface)
            else:
                refused.append(
                    (surface, "admin controls require the validated private admin profile")
                )
            continue
        flag = _SURFACE_FLAGS[surface]
        if _enabled(source, flag):
            allowed.append(surface)
        else:
            refused.append((surface, f"not opted in ({flag} is not set)"))

    return SurfacePolicy(allowed=tuple(allowed), refused=tuple(refused))


def describe(policy: SurfacePolicy) -> str:
    """One safe line for a page footer: which private surfaces this deployment is showing."""
    if not policy.allowed:
        return "private surfaces: none"
    return "private surfaces: " + ", ".join(policy.allowed)
