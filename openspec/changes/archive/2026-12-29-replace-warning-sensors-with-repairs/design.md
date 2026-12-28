# Design

## Context

`State` already exposes `error_code`, `error_name` and `warnings` as typed data. The
current integration maps the warning bits to 9 or 12 entities and exposes the error name
as an always-created diagnostic sensor. The user wants a compact warning mask and
Repair issues for active problems, matching Home Assistant's Repairs model.

## Decisions

- Add `sensor.warnings` as a diagnostic entity only for profiles that have `WARNINGS`.
  Its state is the raw unsigned word, so unknown bits remain visible.
- Keep `binary_sensor.error` as the overall problem flag and `sensor.error_code` as the
  raw code. Remove `sensor.error_name` and all `binary_sensor.warning_*` entities.
- Add `repairs.async_update_repairs(hass, coordinator, state)` called after a successful
  State update. Desired issue ids are scoped by entry id:
  `<entry_id>_error` and `<entry_id>_warning_<name>`.
- Create error repairs with `IssueSeverity.ERROR`, warning repairs with `WARNING`;
  neither is fixable. They are not persistent and are removed by reconciling the issue
  registry with the desired set after each successful poll.
- Error repair placeholders contain the entry title, numeric code and library error
  label (or `unknown`). Warning repairs contain the entry title and bit number, with a
  separate translated title/description for each warning.
- A failed State poll leaves the last repairs untouched. The next successful poll either
  updates or removes them.

## Risks / Trade-offs

- Repairs are less glanceable than sensors but appear in the dedicated Repairs list and
  carry real explanations; the warning mask remains a normal diagnostic sensor.
- A warning bit that remains active keeps one issue; issue creation is idempotent and
  does not churn the registry when values are unchanged.
- Non-persistent issues need one successful poll after restart to reappear, which is
  acceptable for live device state.
