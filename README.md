**English** | [Русский](README.ru.md)

# TURKOV Modbus for Home Assistant

Read-only Home Assistant integration for TURKOV ventilation units over Modbus RTU or a
Modbus TCP gateway. It uses the separate `turkov_modbus` domain so it can coexist with
the cloud/HTTP `turkov` integration.

![TURKOV Zenit Heco ventilation unit](docs/images/turkov-ventilation-unit.jpg)

*Photo: [TURKOV dealer materials — Equipment photos](https://turkov.ru/clients/downloads/) (Zenit Heco X 560 E). Copyright TURKOV LLC.*

## Requirements

- Home Assistant 2026.10.4 or newer
- `turkov-modbus-library==0.1.0`
- A serial adapter on the Home Assistant host or a Modbus TCP gateway
- TURKOV firmware 2.8, 2.9–2.12, 2.13 or 2.14

The integration talks to the unit through Home Assistant's shared `modbus` integration.
It never opens a port or TCP socket itself.

## Installation

Install the repository through HACS or copy `custom_components/turkov_modbus` into the
Home Assistant configuration directory, then restart Home Assistant.

## Configuration

Open **Settings → Devices & services → Add integration → TURKOV Modbus**.

Choose **Serial port** or **Network**, enter the connection parameters and the unit's
bus address (1–247), and let the wizard check `VERSION`. Factory defaults are
**9600 8N1**, address **1**, TCP port **502**. The wizard accepts the entry only after
the unit answers with a supported firmware version.

The integration polls State every 15 seconds; Settings are read at startup and then once
per four State polls. A short run of failed State polls keeps the last
values; after three consecutive failures the entities become unavailable. It never
restarts the entry or closes the shared connection because a poll failed. Successful
polls restore the entities automatically.

## Entities

The first release exposes read-only telemetry:

- outdoor, supply, exhaust, water and heater temperatures;
- D7 temperature and humidity;
- filter contamination and fan power (`M1`, `M2`) in percent;
- fan currents in amperes;
- pressure and valve-position values where supported;
- airflow and air-valve state on 2.14;
- the raw error code and a problem binary sensor;
- one diagnostic bitmask sensor for the documented warning bits;
- repair issues for an active error and each active warning bit, with their decoded
  text; each repair disappears automatically when its condition clears.

The device card shows the model family from `NAME` when known and the firmware minor
version. Firmware 2.13 was tested on a live TURKOV unit; other profiles are based on
the producer's maps.

## Diagnostics and privacy

**Download diagnostics** returns the integration and library versions, firmware
version, profile, connection parameters, last error and raw register words. The serial
port, network address and serial number are replaced with `**REDACTED**`. The report
also works when the device is offline; it then contains the last known State and Settings and an
explicit freshness flag.

## Limitations

- This release is **read-only**. It has no switches, numbers, selects or climate
  controls and sends no Modbus write requests.
- Unknown firmware versions and versions before 2.8 are rejected.
- The full list of supported models is not inferred from `NAME`.
- Raw device facts and the live-check history are kept in the
  [library device facts](https://github.com/sergeyastakhov/turkov-modbus-library/blob/main/docs/vent/DEVICE-FACTS.md).

## Removal

Open **Settings → Devices & services → TURKOV Modbus**, open the entry menu and choose
**Delete**. This removes its entities and config entry. It does not close the shared
`modbus` connection used by other entries.

## Troubleshooting

- **Connection error:** verify the bus address, wiring and serial/TCP parameters.
- **Unsupported firmware:** check the `VERSION` reported by the unit.
- **Entities unavailable:** verify that the unit still answers on the bus and inspect
  the diagnostics' `last_error`.
- **Duplicate entry:** a device with the same normalised link and bus address is
  already configured; use its existing entry or change the address.
