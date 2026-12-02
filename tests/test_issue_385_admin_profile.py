"""The admin profile must fail closed, not merely look private (#385).

Issue #385 makes three things mandatory before any private data or administration capability is
available on the researcher's own machine: the admin profile is **explicitly selected**, it binds
**loopback only**, and it requires **authentication** — with the public demo and the admin profile
mutually exclusive. Each of those is a policy that is easy to state in a document and easy to lose
in a refactor, so they are pinned here.

The gate is a pure function of booleans: it never receives a credential, and its messages must be
safe to render.
"""

from __future__ import annotations

import pytest

from laclaugpt_visualization.admin_profile import (
    ADMIN_MODE_ENV,
    AdminProfileError,
    describe,
    is_admin_mode,
    validate_admin_profile,
)


def _profile(**overrides):
    values = {
        "host": "127.0.0.1",
        "port": 8601,
        "demo_mode": False,
        "password_configured": True,
        "auth_config_configured": False,
    }
    values.update(overrides)
    return validate_admin_profile(**values)


def test_admin_mode_is_explicit_and_off_by_default():
    assert is_admin_mode({}) is False
    for value in ("", "0", "false", "no", "off", "  "):
        assert is_admin_mode({ADMIN_MODE_ENV: value}) is False
    for value in ("1", "true", "YES", " on "):
        assert is_admin_mode({ADMIN_MODE_ENV: value}) is True


def test_a_loopback_bind_with_authentication_is_accepted():
    for host in ("127.0.0.1", "::1", "localhost"):
        assert _profile(host=host).host == host


@pytest.mark.parametrize("host", ["0.0.0.0", "::", "*", "", "   "])
def test_a_wildcard_bind_is_refused(host):
    with pytest.raises(AdminProfileError, match="loopback"):
        _profile(host=host)


@pytest.mark.parametrize("host", ["86.50.228.141", "example.org", "100.115.95.109", "192.168.1.5"])
def test_a_non_loopback_bind_is_refused(host):
    """A LAN or public address is not made safe by the machine being someone's laptop."""
    with pytest.raises(AdminProfileError, match="loopback"):
        _profile(host=host)


def test_missing_authentication_refuses_to_start():
    with pytest.raises(AdminProfileError, match="authentication"):
        _profile(password_configured=False, auth_config_configured=False)


def test_either_authentication_mechanism_is_enough():
    assert (
        _profile(password_configured=True, auth_config_configured=False).authentication
        == "password"
    )
    assert (
        _profile(password_configured=False, auth_config_configured=True).authentication
        == "auth-config"
    )


def test_admin_mode_and_the_public_demo_are_mutually_exclusive():
    with pytest.raises(AdminProfileError, match="mutually exclusive"):
        _profile(demo_mode=True)


def test_a_bad_port_is_refused():
    for port in (0, -1, 70000):
        with pytest.raises(AdminProfileError, match="port"):
            _profile(port=port)


def test_the_verified_profile_carries_no_secret_and_renders_safely():
    profile = _profile(password_configured=True, auth_config_configured=True)
    line = describe(profile)
    assert "127.0.0.1:8601" in line and "loopback only" in line
    assert "auth-config" in line
    assert len(profile.warnings) == 1 and "both authentication mechanisms" in profile.warnings[0]
    # Nothing resembling a credential can appear: the function was only ever given booleans.
    for secret in ("password", "token", "secret"):
        assert secret not in line.casefold()
