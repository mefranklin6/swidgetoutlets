# Development provenance

This project was commissioned as an outlet-focused Home Assistant integration. An earlier effort attempted to modify Michael Kehoe's [haswidget2](https://github.com/michaelkkehoe/haswidget2) work and contributor reports motivated improvements but were not directly implemented or built upon. That source was examined before this project began, but it was determined starting from scratch was the way to go, especially considering that other version has no license.

The runtime here was subsequently written anew against the sources below. It does not import the earlier integration or its client. The previous checkout and its Git history are not included in this standalone directory. No inference about the original author's licensing intentions is made.

## Sources and evidence

| Area | Technical basis |
| --- | --- |
| HTTPS paths, access-key header, capability records, command/state fields | [Swidget Local API](https://docs.swidget.com/) and its publicly linked [API collection](https://docs.swidget.com/api/collections/9781267/TzK15aGE?segregateAuth=true&versionTag=latest) |
| Real outlet metadata and channel capabilities | Read-only summary/state/name requests to the owner's device, 2026-11-29 |
| WebSocket address, credential transport, request/reply correlation | Read-only state and summary queries observed on that device, 2026-11-29; these details were not present in the retrieved manufacturer collection |
| Command/readback behavior and state-change events | Authorized API off/on test against the owner's outlet, 2026-11-29, with independent HTTP and WebSocket observers; see [hardware validation](docs/HARDWARE_VALIDATION.md) |
| Setup, entity identity, runtime ownership, reauthentication, units | [Home Assistant contributor documentation](https://contributors.home-assistant.io/core/integrations/) and installed public APIs matching Core 2026.11.3 |
| Runtime architecture | Newly authored immutable identity/readings, typed partial-update reduction, serialized control operations, and an entry-owned asynchronous event stream |
| Tests | Newly authored synthetic fixtures, protocol/parser tests, Home Assistant lifecycle tests, and local HTTP/WebSocket servers |
| Tooling | Reviewed project-authored Ruff, mypy, Pylint, uv, coverage, CI, and packaging configuration from the preceding local development effort |

Only interface identifiers and independently described behavior were carried into the protocol specification. Manufacturer documentation prose, example programs, original upstream implementations, and private device responses are not bundled. Synthetic test identities and names are unrelated to the real device. No claim is made that a text-similarity check establishes legal independence.

## Acknowledgments and license scope

Thanks to Michael Kehoe for the earlier integration and `r0b0tb4c0n` for reporting excessive logging and missing awaits in that project. Their implementations and PR patches were not imported into this new runtime.

 [LICENSE](LICENSE) grants no rights in the old repository, manufacturer documentation, or dependencies. Dependencies keep their own licenses. The license does grant you permission to take this work and expand upon it, sell it, make it your own, etc.

