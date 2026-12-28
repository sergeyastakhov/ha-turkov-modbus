# Proposal

## Why

The integration created one disabled `binary_sensor` for every documented warning bit
and a separate diagnostic sensor with the textual error label. On a 2.14 unit that is
12 warning entities with no direct value, while the actionable information is hidden in
the entity list. A warning mask and Home Assistant Repair issues express the same data
without multiplying entities.

## What Changes

- Replace per-bit warning `binary_sensor` entities with one diagnostic `sensor.warnings`
  whose state is the raw warning bitmask.
- Remove the separate `error_name` diagnostic sensor.
- Create one Repair issue for an active `ERROR` and one for each active documented
  warning bit, including a translated explanation. Unknown bits stay in the mask and do
  not invent known warnings.
- Remove Repair issues automatically when the error or warning bit disappears on the
  next successful State update.
- Update translations, icons, README, live-check notes and tests.

## Impact

- User-visible entity set and repairs change; the protocol contract is unchanged and
  remains read-only.
- No library, config-flow or diagnostics schema changes are required: diagnostics still
  exposes raw State including `warnings`, `error_code` and `error_name`.
- Repairs are recreated from fresh State after a restart and are not persistent.
