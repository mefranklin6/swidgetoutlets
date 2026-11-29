# Supported protocol and evidence

Reference: [manufacturer API](https://docs.swidget.com/) and its [published collection](https://docs.swidget.com/api/collections/9781267/TzK15aGE?segregateAuth=true&versionTag=latest). Interface names below are protocol identifiers; no example implementation is reproduced.

The documented HTTPS resources under `/api/v1/` are `summary`, `state`, `name`, and `command`. Requests authenticate through `x-secret-key`. Summary metadata identifies the host and lists component IDs with supported functions. Host components advertising `toggle` can be switched; `power` supplies instantaneous consumption through `current`. An explicit toggle command addresses `host.components.<id>.toggle.state`, with `on` or `off` as its value. Commands are followed by a state read; no automatic command retry occurs.

## Direct observations: 2026-11-29

Read-only requests succeeded against the owner's outlet: model `HK_PICO_1`, firmware `1.6.146`, host type `outlet_20a`, insert type `control`. Component `0` advertised switching and power; component `1` advertised power only. The insert supplied no sensor components. HTTP state also supplied Wi-Fi signal data.

Read-only queries to WSS `/api/v1/sock` succeeded with the access key in the query string. Requests containing `type` and `request_id` returned correlated top-level objects. The initial implementation requests `state`; metadata comes from HTTPS. This WebSocket behavior is supported by direct observation, not by a WebSocket section in the retrieved collection. API-command state-change events were subsequently confirmed by an independent WebSocket observer; manual button events remain unverified.

The manufacturer's saved Get Name response example contains state fields; the client therefore treats a valid friendly-name response as optional. Full HTTP snapshots replace readings; partial WebSocket updates preserve fields not supplied. Missing or invalid measurements stay unknown; zero remains zero.

## Boundaries

The initial release supports outlet hosts, power readings, and signal diagnostics. Insert sensors/controls, discovery, provisioning, firmware changes, reset, and identify/blink are deferred. Network operations and idle probes are bounded, and session ownership stays with Home Assistant. The earlier observations were read-only. A separately authorized API off/on cycle is recorded in [hardware validation](HARDWARE_VALIDATION.md); it ended with power verified on. No firmware, provisioning, or configuration settings were changed.
