# Hardware validation: 2026-11-29

Target: **11616781 SWIDGET OUTLET W/WI-FI INSERT**, model `HK_PICO_1`, firmware `1.6.146`, host `outlet_20a`, basic `control` insert. The owner authorized an off/on test with a blank access key and required leaving power on.

The test imported the standalone project's actual `LocalOutlet` implementation. A second client independently listened to WebSocket events, so HTTP command readback could not masquerade as a received push event.

| Check | Result |
| --- | --- |
| Initialize metadata, name, and state with blank key | Passed |
| Advertised channels | One controllable receptacle; two power channels |
| Initial power state | On |
| Send OFF once and read back over HTTPS | Off confirmed immediately |
| Observe OFF through the independent WebSocket client | Passed |
| Send ON once and read back over HTTPS | On confirmed immediately |
| Observe ON through the independent WebSocket client | Passed |
| Listener remains active for a 35-second idle interval | Passed |
| Close and reopen the event stream | Passed; reopened stream reported on |
| Final restoration and fresh HTTP confirmation | **On verified** |
| Both power readings without attached load | 0 W before and after testing |
| Await listener cancellation and close the owned test session | Passed |

The test's `finally` path explicitly requested ON and fetched a fresh state confirmation. No firmware, provisioning, authentication configuration, or other settings were changed. Private addresses and device identifiers are omitted from this record; raw device responses are not shipped.

These results verify API operation against this hardware, not electrical load switching or every deployment scenario. Still pending: manual button events, measurements under a known load, recovery from an actual network outage, testing through an installed Home Assistant entry, and Marketplace installation/update. Automated coverage results are independent of these hardware checks.
