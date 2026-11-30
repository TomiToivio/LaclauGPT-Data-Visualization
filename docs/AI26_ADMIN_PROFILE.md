# Private researcher admin profile (#385)

A third deployment profile beside the Laskin development service and the public demo, for the
researcher's own machine. This page documents what is implemented today and what is not: the
profile gate. The settings editor, chat, distributed status/log views and the research-view parity
work described in #385 are **not** implemented yet, and this page does not claim otherwise.

## Selecting it

```bash
LACLAUGPT_VIS_ADMIN_MODE=1 \
LACLAUGPT_VIS_SERVER_HOST=127.0.0.1 \
LACLAUGPT_VIS_SERVER_PORT=8601 \
LACLAUGPT_VIS_DEMO_PASSWORD='<from your private environment>' \
python -m streamlit run src/laclaugpt_visualization/ai26_dashboard.py
```

The flag is an explicit selection, never inferred. Absent or false, the dashboard behaves exactly
as before.

## Preconditions, checked before any page renders or any corpus is read

| Condition | Behaviour when it fails |
| --- | --- |
| `LACLAUGPT_VIS_ADMIN_MODE` truthy | off by default; not admin |
| Host is `127.0.0.1`, `::1` or `localhost` | refuses: `0.0.0.0`, `::`, `*`, empty, LAN and public addresses are all rejected |
| A port in 1–65535 | refuses |
| Authentication configured — `LACLAUGPT_VIS_DEMO_PASSWORD` or an auth config file | refuses to start; hiding a page is not access control |
| Not the public demo | refuses: admin and demo are mutually exclusive, so admin routes cannot appear inside a public copy |

The checks live in `src/laclaugpt_visualization/admin_profile.py` as a pure function over booleans.
It never receives, holds or renders a credential, and its messages are safe to display. The page
header shows one line — host, port, which authentication mechanism, "loopback only" — so an
operator can see the profile they actually got.

## What this is not

- Not a deployment: nothing here binds a port on its own, and no service was added.
- Not the public demo's problem: the demo path is untouched, and demo mode still returns before any
  admin code runs.
- Not an authorization model: authentication is configured, but viewer/administrator role
  separation, server-side authorization for control operations, session lifetime and CSRF
  protections belong to the increments that add those control operations.

## Related

- [`AI26_RESEARCH_ASSISTANT.md`](AI26_RESEARCH_ASSISTANT.md) — the chat client this profile will host.
- [`AI26_DASHBOARD_HANDOVER.md`](AI26_DASHBOARD_HANDOVER.md) — the public demo's boundary, which this
  profile must never breach.

## Private surfaces are decided by policy, not by a flag

`surface_policy.resolve_surfaces(demo_mode=…, admin_profile_validated=…)` answers the next question after
the profile itself: may *this* page render the research chat, the admin controls, the field reports, the
logs, the internal identifiers? The dashboard now asks it instead of testing
`LACLAUGPT_VIS_RESEARCH_ASSISTANT_ENABLED` inline, so:

- **the public demo renders none of them**, whatever the environment says — a copied demo with a stray
  `LACLAUGPT_VIS_*` variable is a leak, not a configuration;
- **admin controls need the validated profile**, not just the mode flag: `admin_profile_validated` is the
  result of `validate_admin_profile`, so a process that merely claims admin mode unlocks nothing;
- every other surface needs its own explicit opt-in, and a refusal carries the reason that will be shown.

Tests: `tests/test_issue_385_surface_policy.py` (demo + every flag set renders nothing, research profile
gets only its own opt-ins, admin controls need both signals, false-looking flag values do not count).
