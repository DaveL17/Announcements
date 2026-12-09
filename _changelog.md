### v2025.2.10
- Fixes announcement states leaking between Announcements devices and accumulating duplicates:
  `get_device_state_list` appended to Indigo's cached state list for the device type instead of a copy.
- Fixes announcement names that Indigo can't use as state ids (e.g., containing an apostrophe, hyphen, period or
  non-ASCII letter) being accepted on save. Names must now start with a letter and contain only letters, numbers,
  spaces and underscores. Existing announcements with such names are skipped from the state list with a warning
  instead of breaking the device's whole state list.
- Fixes `device_start_comm` failing to start a device when its state list refresh raises; the failure is now logged
  and the device still starts.
- Fixes the Refresh Announcement action logging success when the configured announcement no longer exists; it now
  logs a warning and does not rewrite the announcements file.
- Fixes a traceback when `None` is selected as the device in the Refresh Announcement or Speak Announcement action
  dialog. Saving either action without a device and announcement selected is now refused with a field error, and
  an existing action saved that way logs a warning when run instead of raising.
- Fixes one malformed announcement entry stopping the rest of its device's announcements from refreshing, and
  an unparseable `Refresh` or `nextRefresh` value escaping the refresh thread. Each entry is now handled on its own
  and skipped with a warning naming the device.
- Stops writing `onOffState` on every refresh pass when nothing changed. Every write moves the device's
  `lastSuccessfulComm`; the Salutations device was written every 15 seconds.
- The Speak Announcement action now says whether its source device/variable no longer exists or the device no
  longer has the chosen announcement, instead of one generic message.
- Fixes an error when opening the config dialog for a new device: the plugin tried to disable a device that
  doesn't exist yet. A device disabled while its dialog is open is now re-enabled by the plugin on Save or
  Cancel, and `get_device_config_ui_values` returns a `(values, errors)` tuple as documented.
- Adds a strict fake device for unit tests that rejects undeclared state keys and uses the real
  `updateStateOnServer` signature.
- Fixes two announcement names that differ only by space vs. underscore (e.g., `Good Morning` and `Good_Morning`)
  being accepted and sharing one device state. Duplicate-name checks now compare state ids, and duplicating an
  announcement whose copy already exists appends ` copy` again instead of creating a second state with the same id.
- Ignores `Contents/Packages` in Git so pip install artifacts can't be committed.

### v2025.2.9 [released]
- Fixes lost updates to the announcements JSON file: wraps every read-modify-write sequence (save, delete,
  duplicate, manual refresh, background refresh thread, startup) in a shared lock so concurrent access no
  longer silently overwrites another operation's changes.
- Hardens `__announcement_file_read__` against a malformed device entry: skips and logs a warning instead of
  raising an unhandled `AttributeError` that could break the entire file read.
- Fixes `__announcement_save__` allowing an edited announcement to be renamed to a name already in use by
  another announcement, which produced duplicate/ambiguous device states.
- Fixes `generator_substitutions` raising an unhandled `KeyError` when generating a substitution with no
  device/variable selected.
- Adds a warning-level log message when `__update_announcements_device__` encounters a malformed announcement
  entry; previously silent at the plugin's default log level.
- Fixes `announcement_refresh_action` not persisting `nextRefresh` after a manual refresh and not stopping
  after the first match, so scheduled refreshes could re-fire early and name collisions could double-update.
- Fixes `nightStart` fallback default (was `21`) to match the documented `Devices.xml` default (`22`).
- Adds missing `-> None` return type annotations to `announcement_update_states_now_action` and
  `refresh_fields`.

### v2025.2.8 [released]
- Fixes inability to edit, create, or save announcements (issue #5): `__announcement_file_read__`
  now converts announcement index keys (inner level) from JSON strings to integers, matching the
  integer lookups used throughout the UI callbacks.

### v2025.2.7
- Expands unit test coverage: adds `TestFormatSpec`, `TestAnnouncementFileIO`, `TestAnnouncementCRUD`, and
  `TestGeneratorList` test classes; adds edge-case tests for non-numeric and malformed datetime values in
  `TestFormatDigits`; patches `indigo.Dict` in `TestValidateDeviceConfigUi` for reliable out-of-host testing.
- Updates `tests/shared` submodule to latest upstream (`TestingBase`): hardens `run_host_script` against
  concurrent IPH3 processes, adds optional `pause_after` parameter to several API methods.

### v2025.2.6 [released]
- Fixes `validate_device_config_ui` for salutations devices returning a 3-tuple `(True, values_dict, {})` on
  success — Indigo requires a 2-tuple on success, causing a `CXmlDict` conversion error when saving a new device.
- Fixes `error_msg_dict` initialized as a plain `dict` instead of `indigo.Dict`, causing the same `CXmlDict`
  conversion error when validation fails (e.g., time periods out of order).

### v2025.2.5 [released]
- Fixes inconsistent default value for `showDebugLevel` in `closed_prefs_config_ui` (was `10`, now matches 
  `__init__` default of `30`).
- Fixes incorrect type annotation for `target_id` parameter in `refresh_fields` (`str` → `int`).
- Removes no-op f-string reassignment in `__update_announcements_device__`.

### v2025.2.4
- Fixes `nextRefresh` not being advanced when a force refresh runs before the scheduled time.
- Fixes key type mismatch (string vs int) when looking up announcements by ID from UI controls.
- Fixes duplicate announcement name deduplication to loop until the generated name is unique.
- Fixes `announcement_refresh_action` name lookup using a lossy underscore-to-space reverse transform.
- Fixes `validate_device_config_ui` returning an inconsistent 2-tuple on success vs 3-tuple on error.

### v2025.2.3
- Fixes bug in `announcement_speak_action` where the variable branch was unreachable.
- Fixes bug in `__update_announcements_device__` where device states accumulated across announcements, causing 
  redundant server updates.
- Adds guard against empty selection in `__announcement_delete__`, `__announcement_duplicate__`, and 
  `__announcement_edit__`.
- Narrows `format_number` format spec allowlist to match actual accepted input.
- Fixes `validate_device_config_ui` error dict type incompatibility in test environment.
- Updates `report_an_issue` URL to the GitHub issues page.

### v2025.2.2
- Validation improvements.
- Adds device creation tests.
- Fixes action callbacks missing the `action` parameter.
- Consolidates duplicative code.
- Adds `.ruff_cache/` and `.pytest_cache/` to `.gitignore`.

### v2025.2.1
- Removes `my_tests` action.
- Adds unit tests for `format_digits` and `announcement_create_id`.
- Converts docstrings to Google style.
- Code cleanup.
- Standardized project `.gitignore` file.
- Removes unused variables from `tests/.env` file.
- Removes empty plugin directories.

### v2025.2.0
- Minor changes to standardized plugin functions.

### v2025.1.0 [released]
- Stability and performance improvements
- Code cleanup

### v2024.1.0
- Improves unit testing.
- Code refinements and enhancements.

### v2023.1.0
- Deprecates Indigo server version check in favor of plist API value.
- Embeds some unit tests (more to come).
- Code refinements.

### v2023.0.1
- Moves saved spoken_announcement_raw to variable log message to debug level.
- Code enhancements.

### v2022.0.7
- Now stores Announcements file as JSON. Will convert legacy database if needed.
- Consolidates file IO code.
  - `__announcement_file_read__()` (new)
  - `__announcement_file_write__()` (new)
- Breaks down state update code.
  - `announcement_update_states()`
    - `update_salutations_device()` (new)
    - `update_announcements_device()` (new)
- Code cleanup.

### v2022.0.6
- Adds function to mirror Speak Text value to a designated variable.
- Adds scripting action to request a copy of the Announcements database.

### v2022.0.5
- Fixes bug where announcements were not being automatically updated.

### v2022.0.4
- Adds foundation for API `3.1`.

### v2022.0.3
- Adds `_to_do_list.md` and changes changelog to Markdown.
- Moves plugin environment logging to plugin menu item (log only on request).

### v2022.0.2
- Fixes bug in `Speak Announcement` action item where executing action doesn't result in spoken announcement.

### v2022.0.1
- Updates plugin for Indigo 2022.1 and Python 3.
- Adds new Action Item to force refresh of all announcements.
- Allows fractional refresh intervals (i.e., 0.5 = 30 seconds, 0.25 = 15 seconds).
- Fixes bug in announcement save validation where duplicate names would cause an illegal XML error.
- Tightens code surrounding errors at plugin startup when announcements file is corrupted or incompatible.
- Adds logging for instances where announcements file is not present at startup.
- Standardizes Indigo method implementation.

### v1.0.21
- Implements Constants.py
- Code refinements

### v1.0.20
- Fixes bug in Announcements to Speak Action configuration where dropdown did not filter to show plugin devices only.

### v1.0.19
- Fixes bug in Announcements device configuration upon first creation.
- Fixes bug in Salutations device where time values not initially validated properly.

### v1.0.18
- Fixes bug in plugin initialization for new plugin installations.

### v1.0.17
- Fixes broken link to logo image in README.md

### v1.0.16
- Fixes bug in generator_state_or_value.
- Fixes bug in substitution generator where only plugin devices may display.

### v1.0.15
- Code refinements.

### v1.0.14
- Fixes bug in device substitution generator where control was only listing devices and not variables.
- Further integration with DLFramework.

### v1.0.13
- Better integration of DLFramework.
- Improved device settings validation.
- Code refinements.

### v1.0.12
- Removes blue text for all displays (views poorly in dark mode).

### v1.0.11
- Improvements to device configuration validation.
- Code refinements.

### v1.0.10
- Removes all references to legacy version checking.

### v1.0.09
- Ensures that the plugin is compatible with the Indigo server version.
- Standardizes SupportURL behavior across all plugin functions.

### v1.0.08
- Fixes bug in substitution generator where generator was returning only plugin devices.

### v1.0.07
- Synchronize self.pluginPrefs in closed_prefs_config_ui().

### v1.0.06
- Changes "En/Disable all Announcements Devices" to "En/Disable all Plugin Devices".

### v1.0.05
- Changes Python lists to tuples where possible to improve performance.

### v1.0.04
- Fixes critical bug where restarting the plugin deletes saved announcements.

### v1.0.03
- Fixes bug when a "Speak Announcement Action" was called when there was no announcement to speak.
- Refines logging.

### v1.0.02
- Removes plugin update notifications.
- Moves announcement settings file to Indigo plugin preferences directory.
- Code refinements.

### v1.0.01
- Takes plugin out of beta.
- Fixes bug where speak action returned all indigo devices and variables instead of only plugin devices.
- Code refinements.

### v0.5.02
- Fixes bug in naming of PluginConfig.xml (which caused problems on systems set up as case-sensitive).
- Code refinements.

### v0.5.01
- Now requires Indigo 7.
- Updates devices states using Indigo API 2.0
- Updates docstrings to Sphinx standard.
- Fixes minor bug in setting of announcement refresh time when new announcements are first created.
- Code refinements.

### v0.4.01
- Updates plugin update checker to use curl to overcome outdated security of Apple's Python install.

### v0.4.0
- Moves plugin to Beta.
- Creates Speak Announcement Action item.
- Adds period, space and comma to allowable datetime and current time modifiers.
- Increments to Indigo API 2.0.

### v0.3.7
- Prepared for Indigo Plugin Store
- Establishes kDefaultPluginPrefs
- Implements indigoPluginUpdateChecker

### v0.3.6
- Code consolidation using DLFramework.
- Code consolidation using pluginConfig templates.
- Implements plugin version update checker.

### v0.3.5
- Fixes bug in substitution generator.

### v0.3.4
- Fixes pydevd import error.

### v0.3.3
- Moves the Refresh Announcements Action item to the devices actions list. (Select Action Group → Device Actions →
  Announcements Controls)
- Improves time banding for salutation selection.
- Adds remote debugging.

### v0.3.2
- Adds Action to update single announcement on demand.
- Fixed bug in announcement refresh interval.
- Consolidates regex substitutions to single function call.

### v0.3.1
- Initial release.
