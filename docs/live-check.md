# TURKOV Modbus integration: live check

This checklist covers the Home Assistant layer. The protocol layer and raw measurements
were checked on a live 2.13 unit using the library bench plan; see the
[library device facts](https://github.com/sergeyastakhov/turkov-modbus-library/blob/main/docs/vent/DEVICE-FACTS.md)
and [research log](https://github.com/sergeyastakhov/turkov-modbus-library/blob/main/docs/vent/RESEARCH-LOG.md).

## Before starting

- The adapter is reachable from the Home Assistant host, preferably directly rather than
  through a temporary RDP COM redirect.
- The TURKOV unit is running, at address 1 if using the factory settings.
- Record the Home Assistant version, unit model, firmware version on the panel and the
  integration/library versions.

## Checklist

1. Add **TURKOV Modbus** from Settings → Devices & services. Check both the serial and TCP
   forms, including default values 9600 8N1, address 1 and TCP port 502.
2. Verify the wizard reads `VERSION` and creates exactly one entry only after a successful
   read. Check the unsupported-firmware and no-answer messages and that entered values stay
   in the form.
3. Load the 2.13 unit and compare D1, D2, D5, D7 temperature/humidity, filter percent, fan
   power M1/M2 and currents with the panel. Confirm the units and disabled-by-default state
   of optional entities.
4. Check that `ERROR = 0` gives a problem flag of off, a diagnostic error-code sensor of 0
   and no error repair. Check that the diagnostic warning-mask sensor exists for 2.13 and
   reads 0, with no warning repairs. If a documented warning bit or a nonzero ERROR becomes
   active, check that a repair with its decoded text appears and disappears again when the
   bit or error clears.
5. Pull the power or otherwise silence the unit. The first two failed polls should keep the
   last state; the third should make entities unavailable without reloading the entry.
   Restore the connection and check that the entity values return automatically.
6. Open reconfigure, change the address to an unused one and confirm that a failed probe
   keeps the old address. Then change to a working address and confirm that the entry and
   entity ids remain and that the new values arrive.
7. Download diagnostics while available and while silent. Check that the report contains
   the profile, versions, last error and raw reads, that the serial port, gateway address
   and serial number are redacted, and that no password or token is present.
8. Save the result under `docs/live-checks/` with the date, HA version, model, firmware and
   any deviations.

For the initial library work, the 2.13 protocol check covered `VERSION = 213`,
`NAME = 3 (Zenit)`, FC03/FC04, 9600 8N1, the full documented map and FC06 setpoint tests.
The HA integration itself still needs the live run above.
