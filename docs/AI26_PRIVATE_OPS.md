# AI26 private operations telemetry (#385)

This additive v1 projection supplements the existing worker heartbeat contract.
It is private operational metadata, not research evidence or an audit log.
The existing heartbeat consumers remain unchanged.

Use a separately authorized AI26 Redis identity with TLS and short connect/read
timeouts. Producers call ai26_ops.publish with a Status at a bounded cadence;
transport failure returns False and must not stop the worker. A producer should
use a stable opaque machine/instance alias and a new boot alias after restart.
Never encode credentials, text, paths or actual hostnames in aliases.
The stream contains only enumerated events and numeric allowlisted counters, no
free-form log message. Raw logs stay on the owning machine.

Keys: laclaugpt:ai26:ops:v1:status:<component>:<instance> (heartbeat TTL);
the corresponding last:<component>:<instance> expires after one day.
events is a bounded stream of 1000 projected status records.
Redis transactions update the three keys together. Consumers call snapshot
with the same heartbeat TTL as producers; missing TTL or expired/future
timestamps are stale. An empty result means no instrumented workers, not
healthy infrastructure. Unavailable Redis is explicit. Never call this
projection from a public or unauthenticated dashboard.

This is a proposed cross-module wire contract; Collection, Analysis and Hermes
must adopt and verify it before operators can rely on distributed coverage.
No real endpoints, credentials, or actual worker data are included.
