"""The private researcher admin profile: loopback-only, authenticated, never the demo (#385).

The admin dashboard is a third deployment profile, beside the Laskin development service and the
public demo. It is the only profile that may administer runtime settings or read private research
data on the researcher's own machine, so its preconditions are checked before any page is rendered:

* **Explicitly selected.** An environment flag, never inferred from the host or the absence of a
  demo flag. A dashboard that becomes an admin surface because something else was unset is exactly
  the failure mode this module exists to prevent.
* **Loopback only.** ``127.0.0.1``/``::1``/``localhost``. Binding ``0.0.0.0`` or a public address
  would expose researcher data and control to the network, and "it is only my laptop" is not an
  access-control decision.
* **Authenticated, or it does not start.** A password gate or an auth config must be configured.
  Missing authentication is a configuration error, not a reason to render an open page.
* **Never the public demo.** The two profiles are mutually exclusive; a process claiming both is
  refused rather than resolved by precedence.

The module deliberately has no Streamlit import: it is the kind of policy that must be testable
without a UI, and callable from a CLI entry point too.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

ADMIN_MODE_ENV = "LACLAUGPT_VIS_ADMIN_MODE"

#: Hosts that mean "this machine only". ``localhost`` is included because it is a name, not an
#: interface, and resolves to loopback on the platforms this dashboard supports.
LOOPBACK_HOSTS: frozenset[str] = frozenset({"127.0.0.1", "::1", "localhost"})

#: Bind values that are never acceptable in admin mode, named so the error can explain itself.
WILDCARD_HOSTS: frozenset[str] = frozenset({"0.0.0.0", "::", "*", ""})

_TRUTHY = {"1", "true", "yes", "on"}


class AdminProfileError(RuntimeError):
    """The admin profile is selected but its preconditions are not met. Fail closed."""


def is_admin_mode(environ: dict[str, str] | None = None) -> bool:
    """Whether this process was explicitly started as the private admin dashboard."""
    source = os.environ if environ is None else environ
    return str(source.get(ADMIN_MODE_ENV, "")).strip().casefold() in _TRUTHY


@dataclass(frozen=True)
class AdminProfile:
    """The verified preconditions, safe to display (they contain no secret)."""

    host: str
    port: int
    authentication: str
    warnings: tuple[str, ...] = field(default_factory=tuple)


def validate_admin_profile(
    *,
    host: str,
    port: int,
    demo_mode: bool,
    password_configured: bool,
    auth_config_configured: bool,
) -> AdminProfile:
    """Return the verified admin profile or raise :class:`AdminProfileError`.

    ``password_configured`` and ``auth_config_configured`` are booleans, not values: this function
    must never receive, hold or report a credential.
    """
    if demo_mode:
        raise AdminProfileError(
            "Admin mode and the public demo are mutually exclusive: this process is configured as "
            "both, which would put admin routes inside a public copy. Refusing to start."
        )

    candidate = (host or "").strip()
    if candidate in WILDCARD_HOSTS:
        raise AdminProfileError(
            f"Admin mode binds to loopback only; {candidate or 'an empty host'} would expose "
            "researcher data and controls to the network. Use 127.0.0.1 or ::1."
        )
    if candidate not in LOOPBACK_HOSTS:
        raise AdminProfileError(
            f"Admin mode binds to loopback only; {candidate!r} is not a loopback address. "
            "Use 127.0.0.1 or ::1, and reach a remote machine through authenticated encrypted "
            "transport instead of a public bind."
        )

    if not 1 <= int(port) <= 65535:
        raise AdminProfileError(f"Admin port {port!r} is not a usable TCP port.")

    if not (password_configured or auth_config_configured):
        raise AdminProfileError(
            "Admin mode requires authentication: configure the password gate or an auth config "
            "file. Hiding a page is not access control, so the dashboard refuses to start without "
            "one rather than render an open admin surface."
        )

    authentication = "auth-config" if auth_config_configured else "password"
    warnings: list[str] = []
    if password_configured and auth_config_configured:
        warnings.append("both authentication mechanisms are configured; the auth config is used")
    return AdminProfile(
        host=candidate, port=int(port), authentication=authentication, warnings=tuple(warnings)
    )


def describe(profile: AdminProfile) -> str:
    """One safe line for the page header: what is protected, and how."""
    return (
        f"Private admin profile · {profile.host}:{profile.port} · "
        f"authentication: {profile.authentication} · loopback only"
    )
