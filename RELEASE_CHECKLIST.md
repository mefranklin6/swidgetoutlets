# Release checklist

- [ ] Review [PROVENANCE.md](PROVENANCE.md) and retain the MIT license and acknowledgments. No old repository files or Git history should be imported into this standalone project.
- [ ] Pass lint, formatting, strict typing, Pylint, tests, coverage gates, packaging, hassfest, and Marketplace validation.
- [ ] Create the planned GitHub repository and publish this directory's contents when ready. No remote, commit, push, or release is created automatically.
- [ ] Match `manifest.json`, project version, and GitHub release version (`0.1.0`).
- [ ] Install through the custom Marketplace repository URL, restart, and add the outlet manually.
- [ ] Verify one controllable receptacle and both power readings, including zero and a known load.
- [x] Verify API off/on commands against the owner's outlet, independent HTTP state readback, and corresponding WebSocket events; restore and verify ON at the end. See [hardware validation](docs/HARDWARE_VALIDATION.md).
- [x] Verify the event stream remains active through a 35-second idle interval and can be reopened.
- [ ] Verify switching through the installed Home Assistant integration and using the physical button, including event updates.
- [ ] Verify unavailable state and automatic recovery after a network interruption; confirm no failed command is replayed.
- [ ] Verify restart, reload, reauthentication, address reconfiguration, and stable entity/device identities.
- [ ] Verify a subsequent Marketplace update preserves configuration and identities.
- [ ] Check diagnostics and normal logs for private information, unawaited coroutines, lingering timers, and leaked sessions.
- [ ] Update hardware-verification claims only after the corresponding checks pass.

Official catalog listing, brand submission, additional inserts, and discovery are later work. Meet the then-current catalog requirements and remove any catalog-only validation ignores before submitting.
