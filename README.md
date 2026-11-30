# Swidget Outlets

A small Home Assistant integration for Swidget Wi-Fi outlets. It uses the manufacturer's local protocol, with no cloud dependency. This standalone project contains a newly written outlet runtime and no inherited code from other implementations. It is not affiliated with Swidget or Home Assistant. See [development provenance](PROVENANCE.md).

## Scope and Reason

This is primarily a project for my own Home Assistant instance. I only have one Swiget Wi-Fi outlet, so scope is limited to outlets with no plans to support more Swiget products at this point. I found the [existing and unlicense Swiget](https://github.com/michaelkkehoe/haswidget2) integration to be of poor quality and possibly abandoned, so I had Codex start from scratch making an outlet-focused integration. If you only need outlets like me, feel free to use this project and submit issues if you find them.

## Supported behavior

- Hosts advertising `outlet` or `outlet_20a`.
- One switch per controllable receptacle; metered-only channels have no switch.
- Separate instantaneous watt readings, including valid zero values.
- Wi-Fi signal diagnostics, disabled by default.
- Push state updates, automatic reconnection, reauthentication, and address/key reconfiguration.

The primary device is **11616781 SWIDGET OUTLET W/WI-FI INSERT**, model `HK_PICO_1`, firmware `1.6.146`. Metadata, state, name, API off/on commands, independent HTTP readback, and WebSocket state-change events have been verified on that device. An idle listener and reopening its stream were also checked; testing ended with the outlet verified on. Manual button operation, measurements under load, network-outage recovery, Home Assistant installation, and Marketplace install/update remain unverified. See the [hardware validation record](docs/HARDWARE_VALIDATION.md). Automated tests use synthetic responses and local servers.

This first release deliberately defers USB/environmental/motion insert entities, automatic discovery, dimmers, wall switches, timers, cameras, provisioning, and firmware management. Power is measured in watts, not accumulated kWh. Reload after changing hardware capabilities. See the [protocol specification](docs/PROTOCOL.md).

## Set up a newly installed outlet

Complete the outlet's physical and Wi-Fi setup before adding it to Home Assistant. This integration connects to an outlet that is already on your local network; it does not provision Wi-Fi, discover outlets automatically, or manage firmware.

1. With the outlet installed and powered, fit the Wi-Fi Insert into the outlet.
2. **Factory reset any Insert previously paired with the Swidget cloud/app before setting it up for local use.** Hold the button on the front of the outlet's **Wi-Fi Insert** for **12–15 seconds**, then release when its LED turns solid red. This erases its network credentials, settings, and automations. Wait for the white startup flashes to finish and the LED to flash green.
3. A green flashing LED indicates discovery mode, which lasts five minutes. If it expires, remove and reinsert the Wi-Fi Insert to restart discovery mode.
4. On a phone or tablet, open Wi-Fi settings and join the network with `Swidget` in its name. Stay connected if warned that it has no internet access.
5. Open the setup portal that appears, or browse to `http://swidget.info`. Enter your home's **2.4 GHz Wi-Fi** network name (SSID) and password; optionally enter a device name.
6. Select **Set Access Key** and choose a local access key. Save it for Home Assistant. Swidget's setup guide also instructs selecting **Enable HTTP (unencrypted) Access** before **Provision**; this integration uses HTTPS and WSS for its connections.
7. Select **Provision** and wait for **Provision Successful**. Save the displayed device information, reconnect your phone to your home network, and confirm Home Assistant can reach the outlet. Find its address in the saved information or your router's DHCP/connected-device list.
8. Add the integration using the steps below, supplying the saved access key (or leaving it blank if none is configured). Enter the bare IP address or hostname—without `https://`, a port, or a path.

These steps follow Swidget's [local Wi-Fi setup guide](https://support.swidget.com/hc/en-us/articles/34515907503892-Swidget-Local-Getting-Connected) and [button factory-reset instructions](https://support.swidget.com/hc/en-us/articles/360058728552-Completing-a-factory-reset-on-an-Insert). Use the local setup portal for this workflow.

A DHCP reservation is recommended after setup so the address remains stable.

## Install from your GitHub repository

Requires Home Assistant **2026.11.3+**; automated tests target exactly 2026.11.3. Future Core releases are not yet verified.

1. Add `https://github.com/mefranklin6/swidgetoutlets` under Marketplace/HACS **Custom repositories**, type **Integration**.
2. Install **Swidget Outlets** and restart Home Assistant.
3. Choose **Settings â†’ Devices & services â†’ Add integration â†’ Swidget Outlets**.
4. Enter the outlet's IP/hostname and access key. Leave the key blank if none is configured. Use a bare address without a scheme, port, or path.

A DHCP reservation is recommended because this version uses manual addresses. Use **Reconfigure** on the entry to change the address or access key. Authentication failures offer a reauthentication flow. Updates use the same Marketplace repository and require a restart when prompted. Official catalog submission is deferred.

### Replacing an older integration

Back up Home Assistant and note the entity IDs used by your automations. Disable the older Swidget entry while testing this integration. Add the outlet afresh; this project does not migrate configuration, entity registries, statistics, or history. After validating it, remove the old entry/package and either rename the new entities to the former IDs or update references. Existing unpublished builds using the `swidgetoutlets` domain should also be removed before this fresh setup.

To uninstall, remove the entries from **Devices & services**, remove the package through Marketplace/HACS, and restart. To roll back, remove this entry/package and restore the former installation or backup.

## Reliability and diagnostics

HTTPS validates identity and obtains authoritative snapshots. WebSocket messages update immutable readings. Transient connection loss marks entities unavailable, logs one warning, and retries from one second up to 60 seconds. An idle connection is probed with a bounded ping/pong exchange. Commands are serialized and never automatically replayed. A failed command raises a UI error without inventing a successful state.

If unavailable, check power, Wi-Fi, routing, and the configured IP address. Missing measurements are unknown rather than zero. Enable the signal entity on the device's entity page if needed. Downloadable diagnostics omit access keys, addresses, names, and MAC identifiers. Home Assistant's standard warning about custom integrations remains expected.

The device uses a local certificate; verification is disabled only for requests to the configured outlet. Use a trusted local network. Keys remain in Home Assistant config-entry storage and are not logged by this integration. Do not post private URLs, raw responses, or keys in [issues](https://github.com/mefranklin6/swidgetoutlets/issues).

## Contributing

Pull requests will be considered if they add fixes or features to Swidget outlets only. Feel free to take what's here and make it your own if you want to add additional devices.

## Development

Use Linux or WSL2/Ubuntu with the checkout inside Linux. Install [uv](https://docs.astral.sh/uv/), then:

```sh
uv sync --locked
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy
uv run --locked pylint custom_components/swidgetoutlets
uv run --locked pytest
uv run --locked python scripts/check_coverage.py
uv run --locked python scripts/check_package.py
uv run --locked pre-commit install
```

Python 3.14.2 and matching official `pytest-homeassistant` helpers are pinned. CI requires at least 95% line and branch coverage and 100% configuration-flow coverage, and runs hassfest and Marketplace validation. Local test servers use loopback; tests do not need a physical outlet or external network. Dependency warnings are separate from integration-originated deprecations, resource leaks, and unawaited coroutines, which fail tests.

For a development Home Assistant instance, copy `custom_components/swidgetoutlets` into the instance's configuration folder, restart, and add the integration. Follow the [release checklist](RELEASE_CHECKLIST.md) before distribution.

## License

New project material is available under the [MIT license](LICENSE). See [PROVENANCE.md](PROVENANCE.md) for sources, acknowledgments, and the limits of this statement.
