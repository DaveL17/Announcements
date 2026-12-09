# noqa pylint: disable=too-many-lines, line-too-long, invalid-name, unused-argument, redefined-builtin, broad-except, fixme

"""
Announcements Indigo Plugin
Author: DaveL17

The Announcements Plugin is used to construct complex announcements for use with text-to-speech tools in Indigo. The
plugin provides a simple call to the indigo.server.speak() hook for simple audio announcements; however, the plugin is
more geared towards creating announcements to be used with more advanced speech tools.
"""

# ================================== IMPORTS ==================================

# Built-in modules
import ast
import datetime as dt
import json
import logging
import os
import re
import shutil
import threading

# Third-party modules
try:
    import indigo  # noqa
    from dateutil import parser  # noqa
except ImportError:
    pass

# My modules
import DLFramework.DLFramework as Dave
from constants import ANNOUNCEMENT_DIALOG_FIELDS, ANNOUNCEMENT_DIALOG_OPEN_FIELDS, DEBUG_LABELS  # noqa
from plugin_defaults import kDefaultPluginPrefs  # noqa

# =================================== HEADER ==================================
__author__    = Dave.__author__
__copyright__ = Dave.__copyright__
__license__   = Dave.__license__
__build__     = Dave.__build__
__title__     = 'Announcements Plugin for Indigo Home Control'
__version__   = '2025.2.10'


# =============================================================================
def _validate_format_spec(spec: str, allowlist: str) -> None:
    """Raise ValueError if any character in spec is not in allowlist.

    Args:
        spec (str): The format specifier string to validate.
        allowlist (str): String of allowable characters.

    Raises:
        ValueError: If spec contains a character not in allowlist.
    """
    for char in spec:
        if char not in allowlist:
            raise ValueError


# =============================================================================
def _is_valid_announcement_name(name: str) -> bool:
    """Return True if an announcement name can be turned into a legal Indigo state id.

    The state id is the name with spaces replaced by underscores, so the name must start with an ASCII letter, contain
    only ASCII letters, digits, spaces and underscores, and must not start with 'xml' (any case). Anything else (an
    apostrophe, hyphen, period or non-ASCII letter, for example) makes Indigo reject the device's state list with
    `LowLevelBadParameterError`.

    Args:
        name (str): The announcement name.

    Returns:
        bool: True if the name is usable as a state id.
    """
    return bool(re.fullmatch(r'[A-Za-z][A-Za-z0-9 _]*', name)) and not name.lower().startswith('xml')


# =============================================================================
def _state_id(name: str) -> str:
    """Return the device state id for an announcement name.

    Spaces become underscores, so two names that differ only by space vs. underscore ('Good Morning' and
    'Good_Morning') share one state id. Duplicate-name checks compare these ids, not the raw names.

    Args:
        name (str): The announcement name.

    Returns:
        str: The state id.
    """
    return name.replace(' ', '_')


# =============================================================================
class Plugin(indigo.PluginBase):
    """Standard Indigo Plugin Class."""

    def __init__(self, plugin_id: str = "", plugin_display_name: str = "", plugin_version: str = "",
                 plugin_prefs: indigo.Dict = None):
        """Plugin initialization.

        Args:
            plugin_id (str): The plugin's unique identifier.
            plugin_display_name (str): The plugin's display name.
            plugin_version (str): The plugin's version string.
            plugin_prefs (indigo.Dict): The plugin's stored preferences.
        """
        super().__init__(plugin_id, plugin_display_name, plugin_version, plugin_prefs)

        # ============================ Instance Attributes ============================
        self.announcements_file   = ""
        # Guards the announcements file against lost updates between the concurrent refresh thread and UI callbacks.
        self._announcements_lock  = threading.RLock()
        # Device ids the plugin disabled when their config dialog opened, to be re-enabled when it closes.
        self._disabled_for_edit: set[int] = set()
        self.debug_level          = int(self.pluginPrefs.get('showDebugLevel', "30"))
        self.pluginIsInitializing = True
        self.pluginIsShuttingDown = False
        self.update_frequency     = int(self.pluginPrefs.get('pluginRefresh', 15))

        # ================================== Logging ==================================
        self.plugin_file_handler.setFormatter(logging.Formatter(fmt=Dave.LOG_FORMAT, datefmt='%Y-%m-%d %H:%M:%S'))
        self.indigo_log_handler.setLevel(self.debug_level)

        # ========================== Initialize DLFramework ===========================
        self.Fogbert = Dave.Fogbert(self)

        self.pluginIsInitializing = False

    # =============================================================================
    def __del__(self) -> None:
        """Destructor for the class.

        Calls the superclass method to ensure things are destroyed gracefully.
        """
        indigo.PluginBase.__del__(self)

    # =============================================================================
    # ============================== Indigo Methods ===============================
    # =============================================================================
    def closed_device_config_ui(self, values_dict: indigo.Dict=None, user_cancelled: bool=False, type_id: str= "", dev_id: int=0) -> None:  # noqa
        """Standard Indigo method called when device preferences dialog is closed.

        Args:
            values_dict (indigo.Dict): The dialog's current values.
            user_cancelled (bool): True if the user cancelled the dialog.
            type_id (str): The device type identifier.
            dev_id (int): The device ID.
        """
        # Re-enable the device if get_device_config_ui_values disabled it, whether the dialog was saved or cancelled.
        # This must happen before the forced refresh below, which skips disabled devices.
        if dev_id in self._disabled_for_edit:
            self._disabled_for_edit.discard(dev_id)
            try:
                indigo.device.enable(dev_id, value=True)
            except Exception:
                self.logger.warning("Unable to re-enable device %s after editing; enable it manually.", dev_id)
                self.logger.debug("Error: ", exc_info=True)

        if not user_cancelled:
            self.announcement_update_states(force=True)
            self.logger.debug("closed_device_config_ui()")
        else:
            self.logger.debug("Device configuration cancelled.")

    # =============================================================================
    def closed_prefs_config_ui(self, values_dict: indigo.Dict=None, user_cancelled: bool=False) -> indigo.Dict:  # noqa
        """Standard Indigo method called when plugin preferences dialog is closed.

        Args:
            values_dict (indigo.Dict): The dialog's current values.
            user_cancelled (bool): True if the user cancelled the dialog.

        Returns:
            indigo.Dict: The updated values dict.
        """
        if not user_cancelled:
            # Ensure that self.pluginPrefs includes any recent changes.
            for k in values_dict:
                self.pluginPrefs[k] = values_dict[k]

            # Debug Logging
            self.debug_level = int(values_dict.get('showDebugLevel', 30))
            self.indigo_log_handler.setLevel(self.debug_level)
            indigo.server.log(f"Logging level: {DEBUG_LABELS[self.debug_level]} ({self.debug_level})")

            # Plugin-specific actions
            self.update_frequency = int(values_dict.get('pluginRefresh', 15))

            # Update the devices to reflect any changes
            self.announcement_update_states()
            self.logger.debug("Plugin prefs saved.")

        else:
            self.logger.debug("Plugin prefs cancelled.")

        return values_dict

    # =============================================================================
    def device_start_comm(self, dev: indigo.Device) -> None:  # noqa
        """Standard Indigo method called when device comm is enabled.

        A failure to refresh the state list is logged rather than raised, so the device still starts and one bad
        device cannot stop the others.

        Args:
            dev (indigo.Device): The Indigo device object.
        """
        try:
            dev.stateListOrDisplayStateIdChanged()
        except Exception:
            self.logger.error(
                "Unable to refresh the state list for device \"%s\". An announcement name may not be usable as a "
                "state id; rename it to use only letters, numbers and spaces.", dev.name
            )
            self.logger.debug("Error: ", exc_info=True)
        dev.updateStateOnServer('onOffState', value=True, uiValue=" ")

    # =============================================================================
    @staticmethod
    def device_stop_comm(dev: indigo.Device) -> None:  # noqa
        """Standard Indigo method called when device comm is disabled.

        Args:
            dev (indigo.Device): The Indigo device object.
        """
        dev.updateStateOnServer('onOffState', value=False, uiValue=" ")

    # =============================================================================
    def get_device_config_ui_values(self, values_dict: indigo.Dict=None, type_id: str="", dev_id: int=0) -> tuple:  # noqa
        """Standard Indigo method called when device config menu is opened.

        Args:
            values_dict (indigo.Dict): The dialog's current values.
            type_id (str): The device type identifier.
            dev_id (int): The device ID (0 for a device that is being created).

        Returns:
            tuple[indigo.Dict, indigo.Dict]: The updated values dict and an empty errors dict.
        """
        # Disable an existing, enabled device while it's being edited; closed_device_config_ui re-enables it. A new
        # device has no id yet (dev_id 0), and indigo.device.enable(0) raises ElementNotFoundError.
        if dev_id and dev_id in indigo.devices and indigo.devices[dev_id].enabled:
            indigo.device.enable(dev_id, value=False)
            self._disabled_for_edit.add(dev_id)

        # Ensure that the dialog opens with fresh fields.
        if type_id == 'announcementsDevice':
            for key in ANNOUNCEMENT_DIALOG_OPEN_FIELDS:
                values_dict[key] = ''

        return values_dict, indigo.Dict()

    # =============================================================================
    def get_device_state_list(self, dev: indigo.Device=None) -> list:  # noqa
        """Standard Indigo method to provide dynamic state list definition information.

        Args:
            dev (indigo.Device): The Indigo device object.

        Returns:
            list: The updated device state list.
        """
        local_vars = {}

        if dev.deviceTypeId not in self.devicesTypeDict:
            return []

        # Copy the list: devicesTypeDict holds Indigo's cached list for the device type, and appending to it directly
        # would leak this device's announcement states into every other device of the type, and add duplicates on
        # every call.
        default_states_list = list(self.devicesTypeDict[dev.deviceTypeId]['States'])

        # Open the announcements file and load the contents
        local_vars['announcements'] = self.__announcement_file_read__()

        # Sort the dict and create a list of tuples.
        try:
            announcement_list = [
                (key, local_vars['announcements'][dev.id][key]['Name'])
                for key in local_vars['announcements'][dev.id]
            ]
        except KeyError:
            announcement_list = []

        # Iterate through the list of tuples and save each announcement name as a device key. Keys (state id's) can't
        # contain Unicode or punctuation. A name saved before validation was tightened is skipped (with a warning)
        # rather than added, because one illegal state id makes Indigo reject the device's whole state list.
        for thing in announcement_list:
            if not _is_valid_announcement_name(thing[1]):
                self.logger.warning(
                    "Announcement \"%s\" on device \"%s\" has a name that can't be used as a state id, so it has no "
                    "state. Rename it to use only letters, numbers and spaces.", thing[1], dev.name
                )
                continue
            thing_name         = _state_id(thing[1])
            announcement_state = self.getDeviceStateDictForStringType(thing_name, thing_name, thing_name)
            default_states_list.append(announcement_state)

        return default_states_list

    # =============================================================================
    def run_concurrent_thread(self) -> None:  # noqa
        """Standard Indigo concurrent thread."""
        try:
            while True:
                self.update_frequency = int(self.pluginPrefs.get('pluginRefresh', 15))
                self.announcement_update_states()
                self.sleep(self.update_frequency)
        except self.StopThread:
            pass

    # =============================================================================
    def startup(self) -> None:
        """Standard Indigo startup method."""

        # ============================ Audit Announcements ============================
        path_string             = "/Preferences/Plugins/com.fogbert.indigoplugin.announcements.txt"
        self.announcements_file = f"{indigo.server.getInstallFolderPath()}{path_string}"
        self.initialize_announcements_file()

        # ===================== Delete Out of Date Announcements =====================
        with self._announcements_lock:
            # Open the announcements file and load the contents
            infile = self.__announcement_file_read__()

            # Look at each plugin device id and delete any announcements if there is no longer an associated device.
            del_keys = [key for key in infile if key not in indigo.devices]

            if len(del_keys) > 0:
                _ = [infile.pop(key, None) for key in del_keys]

            # Look at each plugin device and construct a placeholder if not already present.
            for dev in indigo.devices.iter('self'):
                if dev.id not in infile:
                    infile[dev.id] = {}

            # Open the announcements file and save the new dict.
            self.__announcement_file_write__(infile)

    # =============================================================================
    def validate_device_config_ui(self, values_dict: indigo.Dict=None, type_id: str="salutationsDevice", dev_id: int=0) -> tuple:  # noqa
        """Standard Indigo method called before device config dialog is closed.

        Args:
            values_dict (indigo.Dict): The dialog's current values.
            type_id (str): The device type identifier.
            dev_id (int): The device ID.

        Returns:
            tuple[bool, indigo.Dict]: Validation result and the values dict.
        """
        error_msg_dict = indigo.Dict()

        # Announcements device - We do Announcements Device validation elsewhere in the code.
        if type_id == 'announcementsDevice':
            return True, values_dict

        # Salutations device
        if type_id == 'salutationsDevice':
            try:
                if not (
                    int(values_dict['morningStart'])
                    < int(values_dict['afternoonStart'])
                    < int(values_dict['eveningStart'])
                    < int(values_dict['nightStart'])
                ):
                    for key in ('morningStart', 'afternoonStart', 'eveningStart', 'nightStart'):
                        error_msg_dict[key] = "Each start time must be greater than the prior one."

            except ValueError:
                for key in ('morningStart', 'afternoonStart', 'eveningStart', 'nightStart'):
                    error_msg_dict[key] = "You must set *all* the time controls to proceed. Otherwise, select cancel."

            message_fields = (
                'morningMessageIn',   'morningMessageOut',
                'afternoonMessageIn', 'afternoonMessageOut',
                'eveningMessageIn',   'eveningMessageOut',
                'nightMessageIn',     'nightMessageOut',
            )
            for field in message_fields:
                if not values_dict.get(field, '').strip():
                    error_msg_dict[field] = "Message cannot be empty."

        if len(error_msg_dict) > 0:
            return False, values_dict, error_msg_dict

        self.announcement_update_states()
        return (True, values_dict)

    # =============================================================================
    @staticmethod
    def validate_action_config_ui(values_dict: indigo.Dict=None, type_id: str="", dev_id: int=0) -> tuple:  # noqa
        """Standard Indigo method called before an action config dialog is closed.

        The Refresh Announcement and Speak Announcement actions both need a device and an item; 'None' is offered in
        the menus but can't be acted on, so it is refused on Save.

        Args:
            values_dict (indigo.Dict): The dialog's current values.
            type_id (str): The action type identifier.
            dev_id (int): The device ID.

        Returns:
            tuple[bool, indigo.Dict] or tuple[bool, indigo.Dict, indigo.Dict]: Validation result, the values dict
            and, on failure, the errors dict.
        """
        item_fields = {'refreshAnnouncementData': 'announcementToRefresh', 'announcement_speak': 'announcementToSpeak'}
        if type_id not in item_fields:
            return True, values_dict

        error_msg_dict = indigo.Dict()
        if values_dict.get('announcementDeviceToRefresh', 'None') in ('', 'None'):
            error_msg_dict['announcementDeviceToRefresh'] = "Please select a device."
        if values_dict.get(item_fields[type_id], 'None') in ('', 'None'):
            error_msg_dict[item_fields[type_id]] = "Please select an announcement."

        if len(error_msg_dict) > 0:
            error_msg_dict['showAlertText'] = (
                "Configuration Errors\n\nThere are one or more settings that need to be corrected. Fields requiring "
                "attention will be highlighted."
            )
            return False, values_dict, error_msg_dict

        return True, values_dict

    # =============================================================================
    # ============================== Plugin Methods ===============================
    # =============================================================================
    @staticmethod
    def __clear_announcement_fields__(values_dict: indigo.Dict) -> indigo.Dict:
        """Clear announcement input fields and reset the edit flag.

        Args:
            values_dict (indigo.Dict): The dialog's current values.

        Returns:
            indigo.Dict: The updated values dict with cleared fields.
        """
        for key in ANNOUNCEMENT_DIALOG_FIELDS:
            values_dict[key] = ''
        values_dict['editFlag'] = False
        return values_dict

    # =============================================================================
    @staticmethod
    def __announcement_clear__(values_dict: indigo.Dict=None, type_id: str="", target_id: int=0) -> indigo.Dict:  # noqa
        """Clear announcement data from input fields.

        Clears whatever is in the Announcement textfield.

        Args:
            values_dict (indigo.Dict): The dialog's current values.
            type_id (str): The device type identifier.
            target_id (int): The target device ID.

        Returns:
            indigo.Dict: The updated values dict with cleared fields.
        """
        return Plugin.__clear_announcement_fields__(values_dict)

    # =============================================================================
    @staticmethod
    def announcement_create_id(temp_dict: dict=None) -> int:  # noqa
        """Create a unique ID number for the announcement.

        In order to properly track the various announcement strings, we must assign each one a unique ID number. We
        check to see if the number has already been assigned to another announcement and, if not, the new ID is
        assigned.

        Args:
            temp_dict (dict): The current announcements dict to check for ID collisions.

        Returns:
            int: A unique announcement ID.
        """
        local_vars = {}  # noqa

        # Create a new index number.
        local_vars['index'] = id('dummy object')

        # If the new index happens to exist, repeat until unique.
        while local_vars['index'] in temp_dict:
            local_vars['index'] += 1

        return local_vars['index']

    # =============================================================================
    def __announcement_delete__(self, values_dict: indigo.Dict=None, type_id: str="", dev_id: int=0) -> indigo.Dict:  # noqa
        """Delete the highlighted announcement.

        Called when user clicks the Delete Announcement button.

        Args:
            values_dict (indigo.Dict): The dialog's current values.
            type_id (str): The device type identifier.
            dev_id (int): The device ID.

        Returns:
            indigo.Dict: The updated values dict.
        """
        if not values_dict.get('announcementList'):
            return values_dict

        with self._announcements_lock:
            # Open the announcements file and load the contents
            announcements = self.__announcement_file_read__()

            index = int(values_dict['announcementList'])
            del announcements[dev_id][index]

            # Open the announcements file and save the new dict.
            self.__announcement_file_write__(announcements)

        return self.__clear_announcement_fields__(values_dict)

    # =============================================================================
    def __announcement_duplicate__(self, values_dict: indigo.Dict=None, type_id: str="", dev_id: int=0) -> indigo.Dict:  # noqa
        """Create a duplicate of the selected announcement.

        Called when user clicks the Duplicate Announcement button.

        Args:
            values_dict (indigo.Dict): The dialog's current values.
            type_id (str): The device type identifier.
            dev_id (int): The device ID.

        Returns:
            indigo.Dict: The updated values dict.
        """
        if not values_dict.get('announcementList'):
            return values_dict

        index = int(values_dict['announcementList'])
        self.logger.info("Announcement to be duplicated: %s", index)

        with self._announcements_lock:
            # Open the announcements file and load the contents
            announcements = self.__announcement_file_read__()

            # Create a new announcement.
            temp_dict = announcements[dev_id]

            # Append " copy" until the new name's state id is unused, so duplicating twice can't create two states with
            # one id.
            used_state_ids = {_state_id(entry['Name']) for entry in temp_dict.values()}
            new_name       = temp_dict[index]['Name'] + " copy"
            while _state_id(new_name) in used_state_ids:
                new_name += " copy"

            new_index                            = self.announcement_create_id(temp_dict)
            temp_dict[new_index]                 = {}
            temp_dict[new_index]['Name']         = new_name
            temp_dict[new_index]['Announcement'] = announcements[dev_id][index]['Announcement']
            temp_dict[new_index]['Refresh']      = announcements[dev_id][index]['Refresh']
            temp_dict[new_index]['nextRefresh']  = announcements[dev_id][index]['nextRefresh']

            # Set the dict element equal to the new list
            announcements[dev_id] = temp_dict

            # Open the announcements file and save the new dict.
            self.__announcement_file_write__(announcements)

        return values_dict

    # =============================================================================
    def __announcement_edit__(self, values_dict: indigo.Dict=None, type_id: str="", dev_id: int=0) -> indigo.Dict:  # noqa
        """Load the selected announcement for editing.

        Called when user clicks the Edit Announcement button.

        Args:
            values_dict (indigo.Dict): The dialog's current values.
            type_id (str): The device type identifier.
            dev_id (int): The device ID.

        Returns:
            indigo.Dict: The updated values dict with the selected announcement loaded.
        """
        if not values_dict.get('announcementList'):
            return values_dict

        self.logger.debug("Editing the %s announcement", values_dict['announcementName'])

        # Open the announcements file and load the contents
        announcements = self.__announcement_file_read__()
        temp_dict     = announcements[dev_id]

        # Get the selected announcement index and populate the UI elements.
        index                              = int(values_dict['announcementList'])
        values_dict['announcementIndex']   = index
        values_dict['announcementName']    = temp_dict[index]['Name']
        values_dict['announcementRefresh'] = temp_dict[index]['Refresh']
        values_dict['announcementText']    = temp_dict[index]['Announcement']
        values_dict['editFlag']            = True

        return values_dict

    # =============================================================================
    def __announcement_file_read__(self) -> dict:
        """Load the announcements file and return its contents.

        Returns:
            dict: The announcements data keyed by device ID.
        """
        with self._announcements_lock, open(self.announcements_file, mode='r', encoding="utf-8") as infile:
            d = infile.read()
            # source is JSON
            try:
                d = json.loads(d)  # yields dict

            # source is not JSON
            except json.decoder.JSONDecodeError:
                self.logger.debug("Converting announcements database to JSON")
                d = ast.literal_eval(node_or_string=d)  # yields dict

                with open(self.announcements_file, 'w', encoding="utf-8") as outfile:
                    json.dump(d, outfile, ensure_ascii=False, indent=4)

        # Convert the string keys to int keys at both levels (JSON always serializes keys as strings). Skip any
        # device entry that isn't itself a dict rather than letting one malformed entry break the whole read.
        result = {}
        for outer_key, outer_val in d.items():
            if not isinstance(outer_val, dict):
                self.logger.warning("Malformed announcements entry for device %s; skipping.", outer_key)
                continue
            result[int(outer_key)] = {int(inner_key): inner_val for inner_key, inner_val in outer_val.items()}
        return result

    # =============================================================================
    def __announcement_file_write__(self, announcements: dict) -> bool:
        """Write the announcements dict to disk.

        Args:
            announcements (dict): The announcements data to persist.

        Returns:
            bool: True if write succeeded.
        """
        # Open the announcements file and write the contents
        with self._announcements_lock, open(self.announcements_file, mode='w', encoding="utf-8") as outfile:
            json.dump(announcements, outfile, ensure_ascii=False, indent=4)
        return True

    # =============================================================================
    def announcement_refresh_action(self, plugin_action: indigo.actionGroup) -> None:
        """Refresh an announcement in response to an Indigo action call.

        Forces an announcement to be refreshed via an Indigo Action Item.

        Args:
            plugin_action (indigo.actionGroup): The Indigo action group object.
        """
        announcement_name = plugin_action.props.get('announcementToRefresh', 'None')
        try:
            device_id = int(plugin_action.props.get('announcementDeviceToRefresh', 'None'))
        except ValueError:
            device_id = None
        if device_id is None or announcement_name in ('', 'None'):
            self.logger.warning(
                "The Refresh Announcement action has no device or announcement selected; nothing refreshed. "
                "Reconfigure the Action."
            )
            return

        try:
            dev = indigo.devices[device_id]
        except KeyError:
            self.logger.warning(
                "The device (ID %s) for the Refresh Announcement action no longer exists; nothing refreshed. "
                "Reconfigure the Action.", device_id
            )
            return

        with self._announcements_lock:
            # Open the announcements file and load the contents
            announcements = self.__announcement_file_read__()

            # Iterate through the keys to find the right announcement to update. Compare state-name forms
            # (spaces → underscores) to avoid reversing a lossy transform.
            announcement_dict = announcements[int(device_id)]
            for key in announcement_dict:
                if _state_id(announcement_dict[key]['Name']) == announcement_name:
                    entry  = announcements[device_id][key]
                    result = self.__process_announcement__(entry['Announcement'])
                    dev.updateStateOnServer(announcement_name, value=result)

                    # Advance nextRefresh so the background thread doesn't re-fire at the stale scheduled time.
                    next_update        = dt.datetime.now() + dt.timedelta(minutes=float(entry['Refresh']))
                    entry['nextRefresh'] = next_update.strftime('%Y-%m-%d %H:%M:%S')
                    break
            else:
                # No announcement matched (e.g., it was renamed or deleted after the Action was configured).
                self.logger.warning(
                    "Announcement \"%s\" not found on device \"%s\"; nothing refreshed. Reconfigure the Action.",
                    announcement_name, dev.name
                )
                return

            self.__announcement_file_write__(announcements)

        self.logger.info("Refreshed %s announcement.", announcement_name)

    # =============================================================================
    def __announcement_save__(self, values_dict: indigo.Dict=None, type_id: str="", dev_id: int=0) -> indigo.Dict:  # noqa
        """Save the current announcement.

        Called when user clicks the Save Announcement button.

        Args:
            values_dict (indigo.Dict): The dialog's current values.
            type_id (str): The device type identifier.
            dev_id (int): The device ID.

        Returns:
            indigo.Dict: The updated values dict.
        """
        error_msg_dict = indigo.Dict()

        with self._announcements_lock:
            # Open the announcements file and load the contents (needed for the duplicate-name check below).
            announcements = self.__announcement_file_read__()

            try:
                temp_dict = announcements[dev_id]
            except KeyError:
                temp_dict = {}

            # Collect the state ids in use on this device, excluding the entry being edited (if any). State ids, not raw
            # names, are compared: 'Good Morning' and 'Good_Morning' would share one state.
            edit_index     = int(values_dict['announcementIndex']) if values_dict['editFlag'] else None
            used_state_ids = {_state_id(temp_dict[key]['Name']) for key in temp_dict if key != edit_index}

            # ============================ Validation Methods =============================
            # Strip leading and trailing whitespace if there is any.
            values_dict['announcementName'] = values_dict['announcementName'].strip()

            # Announcement Name. The name becomes a device state id, so it must be one Indigo accepts.
            if values_dict['announcementName'] in ('', 'REQUIRED',):
                values_dict['announcementName']    = 'REQUIRED'
                error_msg_dict['announcementName'] = "An announcement name is required."
            elif not _is_valid_announcement_name(values_dict['announcementName']):
                error_msg_dict['announcementName'] = (
                    "An announcement name must start with a letter, may contain only letters (A-Z), numbers, spaces "
                    "and underscores, and cannot start with the letters 'xml'."
                )
            elif values_dict['editFlag'] and _state_id(values_dict['announcementName']) in used_state_ids:
                error_msg_dict['announcementName'] = (
                    "An announcement with this name already exists (spaces and underscores count as the same)."
                )

            # Announcement Text
            if values_dict['announcementText'].isspace() or values_dict['announcementText'] in ('', 'REQUIRED',):
                values_dict['announcementText']    = 'REQUIRED'
                error_msg_dict['announcementText'] = "An announcement is required."

            # Refresh time
            try:
                if int(values_dict['announcementRefresh']) <= 0:
                    values_dict['announcementRefresh']    = 1
                    error_msg_dict['announcementRefresh'] = (
                        "The refresh interval must be an integer greater than zero."
                    )
            except ValueError:
                values_dict['announcementRefresh']    = 1
                error_msg_dict['announcementRefresh'] = "The refresh interval must be an integer greater than zero."

            if len(error_msg_dict) > 0:
                error_msg_dict['showAlertText'] = (
                    "Configuration Errors\n\nThere are one or more settings that need to be corrected. Fields "
                    "requiring attention will be highlighted."
                )
                return values_dict, error_msg_dict

            # =============================================================================
            # There are no validation errors, so let's continue.

            # If new announcement, create unique id, then save to dict.
            if not values_dict['editFlag'] and _state_id(values_dict['announcementName']) not in used_state_ids:
                index             = self.announcement_create_id(temp_dict=temp_dict)
                temp_dict[index]  = {
                    'Name': values_dict['announcementName'],
                    'Announcement': values_dict['announcementText'],
                    'Refresh': values_dict['announcementRefresh'],
                    'nextRefresh': f"{dt.datetime.now()}"
                }

            # If key exists, save to dict.
            elif values_dict['editFlag']:
                index                            = int(values_dict['announcementIndex'])
                temp_dict[index]['Name']         = values_dict['announcementName']
                temp_dict[index]['Announcement'] = values_dict['announcementText']
                temp_dict[index]['Refresh']      = values_dict['announcementRefresh']

            # User has created a new announcement with a name already in use. Append " X" until unique.
            else:
                unique_name = f"{values_dict['announcementName']} X"
                while _state_id(unique_name) in used_state_ids:
                    unique_name += " X"
                index            = self.announcement_create_id(temp_dict=temp_dict)
                temp_dict[index] = {
                    'Name': unique_name,
                    'Announcement': values_dict['announcementText'],
                    'Refresh': values_dict['announcementRefresh'],
                    'nextRefresh': f"{dt.datetime.now()}"
                }
                self.logger.warning("Duplicate announcement name found. Temporary correction applied.")

            # Set the dict element equal to the new list
            announcements[dev_id] = temp_dict

            # Open the announcements file and save the new dict.
            self.__announcement_file_write__(announcements)

        # Clear the fields.
        return self.__clear_announcement_fields__(values_dict)

    # =============================================================================
    def announcement_speak(self, values_dict: indigo.Dict=None, type_id: str="", dev_id: int=0) -> indigo.Dict:  # noqa
        """Speak the selected announcement.

        Called when user clicks the Speak Announcement button. If an announcement is selected in the list, that is the
        announcement that will be spoken; if there is announcement data in the text fields, that will be what is spoken.

        Args:
            values_dict (indigo.Dict): The dialog's current values.
            type_id (str): The device type identifier.
            dev_id (int): The device ID.

        Returns:
            indigo.Dict: The updated values dict.
        """
        default_string = "Please select or enter an item to speak."
        result         = ""

        # The user has entered a value in the announcement field. Speak that.
        if len(values_dict['announcementText']) > 0:
            result = self.__process_announcement__(values_dict['announcementText'])
            indigo.server.speak(result, waitUntilDone=False)
            self.logger.info("%s", result)

        # If the announcement field is blank, and the user has selected an announcement in the list.
        elif values_dict['announcementList'] != "":
            # Open the announcements file and load the contents
            announcements = self.__announcement_file_read__()
            announcement_text = announcements[dev_id][int(values_dict['announcementList'])]['Announcement']
            result            = self.__process_announcement__(announcement_text)
            indigo.server.speak(result, waitUntilDone=False)

            self.logger.info("%s", result)

        # Otherwise, let the user know that there is nothing to speak.
        else:
            self.logger.error("%s", default_string)
            indigo.server.speak(default_string, waitUntilDone=False)

        # If enabled in plugin prefs, save copy of the current announcement to variable called
        # 'spoken_announcement_raw'. This is done to allow the Speak Announcement button to trigger speech in another
        # application.
        try:
            if self.pluginPrefs.get('saveToVariable', False):
                indigo.variable.updateValue('spoken_announcement_raw', result)
                self.logger.debug("Announcement saved to variable: `spoken_announcement_raw`")
        # Variable does not exist.
        except ValueError:
            self.logger.warning(
                "Please create an Indigo variable named 'spoken_announcement_raw' or disable the 'Save to Variable' "
                "feature in plugin preferences if it's no longer needed."
            )
        return values_dict

    # =============================================================================
    def announcements_export_action(self, plugin_action: indigo.actionGroup) -> str:  # noqa
        """Return a copy of the announcements database in JSON format.

        The complete database will be returned agnostically.

        Args:
            plugin_action (indigo.actionGroup): The Indigo action group object.

        Returns:
            str: The announcements database serialized as JSON.
        """
        # Open the announcements file and load the contents
        announcements = self.__announcement_file_read__()
        return json.dumps(announcements)

    # =============================================================================
    def announcement_speak_action(self, plugin_action: indigo.actionGroup) -> None:
        """Speak an announcement in response to an Indigo action item.

        Indigo action for speaking any device state or variable value.

        Args:
            plugin_action (indigo.actionGroup): The Indigo action group object.
        """
        item_to_speak = plugin_action.props.get('announcementToSpeak', 'None')
        try:
            item_source = int(plugin_action.props.get('announcementDeviceToRefresh', 'None'))
        except ValueError:
            item_source = None
        if item_source is None or item_to_speak in ('', 'None'):
            self.logger.warning(
                "The Speak Announcement action has no source or item selected; nothing spoken. Reconfigure the Action."
            )
            return

        # Tell "the source is gone" apart from "the source has no such state", so the warning says which to fix.
        try:
            if item_source in indigo.devices:
                dev = indigo.devices[item_source]
                if item_to_speak not in dev.states:
                    self.logger.warning(
                        "Device \"%s\" has no announcement \"%s\" (it may have been renamed or deleted); nothing "
                        "spoken. Reconfigure the Action.", dev.name, item_to_speak
                    )
                    return
                announcement = f"{dev.states[item_to_speak]}"
            elif item_source in indigo.variables:
                announcement = indigo.variables[item_source].value
            else:
                self.logger.warning(
                    "The source (ID %s) for the Speak Announcement action no longer exists; nothing spoken. "
                    "Reconfigure the Action.", item_source
                )
                return
        except KeyError:
            # Deleted between the membership check and the lookup.
            self.logger.warning(
                "The source (ID %s) for the Speak Announcement action no longer exists; nothing spoken.", item_source
            )
            return

        indigo.server.speak(announcement, waitUntilDone=False)

    # =============================================================================
    def __update_salutations_device__(self, dev: indigo.Device) -> None:
        """Update the salutations device states based on the current time of day.

        Args:
            dev (indigo.Device): The salutations device to update.
        """
        states_list = []
        now         = dt.datetime.now()
        today       = dt.datetime.today().date()

        morning_start   = int(dev.pluginProps.get('morningStart', '5'))
        afternoon_start = int(dev.pluginProps.get('afternoonStart', '12'))
        evening_start   = int(dev.pluginProps.get('eveningStart', '17'))
        night_start     = int(dev.pluginProps.get('nightStart', '22'))
        morning         = dt.datetime.combine(today, dt.time(morning_start, 0))
        afternoon       = dt.datetime.combine(today, dt.time(afternoon_start, 0))
        evening         = dt.datetime.combine(today, dt.time(evening_start, 0))
        night           = dt.datetime.combine(today, dt.time(night_start, 0))

        # Determine proper salutation based on the current time.
        if morning <= now < afternoon:
            intro_value = dev.pluginProps.get('morningMessageIn', 'Good morning.')
            outro_value = dev.pluginProps.get('morningMessageOut', 'Have a great morning.')

        elif afternoon <= now < evening:
            intro_value = dev.pluginProps.get('afternoonMessageIn', 'Good afternoon.')
            outro_value = dev.pluginProps.get('afternoonMessageOut', 'Have a great afternoon.')

        elif evening <= now < night:
            intro_value = dev.pluginProps.get('eveningMessageIn', 'Good evening.')
            outro_value = dev.pluginProps.get('eveningMessageOut', 'Have a great evening.')

        else:
            # Covers now >= night AND now < morning (i.e., midnight through morningStart).
            intro_value = dev.pluginProps.get('nightMessageIn', 'Good night.')
            outro_value = dev.pluginProps.get('nightMessageOut', 'Have a great night.')

        # Don't update the device state unless the value has changed.
        if intro_value != dev.states['intro']:
            self.logger.debug("Updating intro to: %s", intro_value)
            states_list.append({'key': 'intro', 'value': intro_value})

        if outro_value != dev.states['outro']:
            self.logger.debug("Updating outro to: %s", outro_value)
            states_list.append({'key': 'outro', 'value': outro_value})

        # Every write moves lastSuccessfulComm (and clears any error state), so only write when something changed.
        if dev.states.get('onOffState') is not True:
            states_list.append({'key': 'onOffState', 'value': True, 'uiValue': " "})
        if states_list:
            dev.updateStatesOnServer(states_list)

    # =============================================================================
    def __process_announcement__(self, text: str) -> str:
        """Substitute variables and apply regex formatting to an announcement string.

        Args:
            text (str): The raw announcement template string.

        Returns:
            str: The fully processed announcement string.
        """
        return self.substitution_regex(announcement=self.substitute(text))

    # =============================================================================
    def __update_announcements_device__(self, dev: indigo.Device, announcements: dict, force: bool = False) -> dict:
        """Update the announcements device states.

        Args:
            dev (indigo.Device): The announcements device to update.
            announcements (dict): The full announcements data dict.
            force (bool): If True, update regardless of scheduled refresh time.

        Returns:
            dict: The updated announcements data dict.
        """
        now         = dt.datetime.now()
        states_list = []

        # Look at each plugin device and construct a placeholder if not already present. This is a placeholder and
        # doesn't actually write the key back to the file.
        if dev.id not in announcements:
            announcements[dev.id] = {}

        # Each entry is handled on its own: a malformed entry is skipped with a warning, and the others are still
        # refreshed and written. nextRefresh is only advanced for an entry whose new value is written below.
        for key, entry in announcements[dev.id].items():
            try:
                state_name = _state_id(entry['Name'])
                try:
                    update_time = parser.parse(entry.get('nextRefresh', '1970-01-01 00:00:00'))
                except (ValueError, OverflowError):
                    self.logger.warning(
                        "Announcement \"%s\" on device \"%s\" has an unreadable next refresh time; refreshing it now.",
                        entry['Name'], dev.name
                    )
                    self.logger.debug("Error: ", exc_info=True)
                    update_time = now - dt.timedelta(minutes=1)

                # If it's time for an announcement to be refreshed (or a force refresh was requested).
                if now >= update_time or force:
                    next_update = now + dt.timedelta(minutes=float(entry['Refresh']))
                    result      = self.__process_announcement__(entry['Announcement'])
                    states_list.append({'key': state_name, 'value': result})

                    # Always advance nextRefresh so a forced update doesn't re-fire every cycle.
                    entry['nextRefresh'] = next_update.strftime('%Y-%m-%d %H:%M:%S')
                    self.logger.debug("%s updated.", entry['Name'])

            except (KeyError, ValueError, TypeError, AttributeError):
                self.logger.warning(
                    "Malformed announcement entry (ID %s) on device \"%s\"; skipping it.", key, dev.name
                )
                self.logger.debug("Error: ", exc_info=True)

        if states_list:
            # Every write moves lastSuccessfulComm, so onOffState is only included when it needs to change.
            if dev.states.get('onOffState') is not True:
                states_list.append({'key': 'onOffState', 'value': True, 'uiValue': " "})
            dev.updateStatesOnServer(states_list)

        return announcements

    # =============================================================================
    def announcement_update_states(self, force: bool = False) -> None:
        """Update the state values of each announcement.

        Refreshes the custom state values of select announcements. The plugin checks every X seconds to see if any
        announcements require a refresh, based on each announcement's individual refresh interval and the time elapsed
        since it was last refreshed.

        Args:
            force (bool): If True, update all announcements regardless of their scheduled refresh time.
        """
        self.logger.debug("Updating announcement states")

        with self._announcements_lock:
            # Load the announcements file and convert to a dict
            announcements = self.__announcement_file_read__()

            for dev in indigo.devices.iter('self'):

                if dev.enabled:

                    # Salutations device
                    if dev.deviceTypeId == 'salutationsDevice':
                        self.__update_salutations_device__(dev)

                    # Announcements device
                    elif dev.deviceTypeId == 'announcementsDevice':
                        announcements = self.__update_announcements_device__(dev, announcements, force)

            # Open the announcements file and save the updated dict.
            self.__announcement_file_write__(announcements)

    # =============================================================================
    def announcement_update_states_now(self) -> None:
        """Force all announcement updates via menu item call.

        Calls announcement_update_states() with force=True, causing all announcements to be updated regardless of their
        scheduled refresh time.
        """
        self.announcement_update_states(force=True)
        self.logger.info("All announcements updated.")

    # =============================================================================
    def announcement_update_states_now_action(self, action: indigo.actionGroup=None) -> None:  # noqa
        """Force all announcement updates via action item call.

        Delegates to announcement_update_states_now(), causing all announcements to be updated regardless of their
        scheduled refresh time.

        Args:
            action (indigo.actionGroup): The Indigo action group object.
        """
        self.announcement_update_states_now()

    # =============================================================================
    def __set_all_device_comms__(self, enabled: bool) -> None:
        """Enable or disable communication for all plugin-defined devices.

        Args:
            enabled (bool): True to enable devices, False to disable.
        """
        action_label = "unkill" if enabled else "kill"
        for dev in indigo.devices.itervalues("self"):
            try:
                indigo.device.enable(dev, value=enabled)
            except ValueError:
                self.logger.critical("Exception when trying to %s all comms.", action_label)
                self.logger.debug("Error: ", exc_info=True)

    # =============================================================================
    def comms_kill_all(self, action: indigo.actionGroup = None) -> None:  # noqa
        """Disable communication for all plugin-defined devices.

        Sets the enabled status of all plugin devices to False.
        """
        self.__set_all_device_comms__(enabled=False)

    # =============================================================================
    def comms_unkill_all(self, action: indigo.actionGroup = None) -> None:  # noqa
        """Enable communication for all plugin-defined devices.

        Sets the enabled status of all plugin devices to True.
        """
        self.__set_all_device_comms__(enabled=True)

    # =============================================================================
    def format_digits(self, match: re.Match) -> str:
        """Format announcement digits based on announcement criteria.

        Determines the proper formatting routine to use when converting target values to the specified format, then
        delegates to the appropriate formatter.

        Args:
            match (re.Match): The regex match object containing the value and format spec groups.

        Returns:
            str: The formatted result string.
        """
        match1: str = match.group(1)  # the string to be formatted
        match2: str = match.group(2)  # the format specification
        match1 = match1.replace('<<', '')
        match2 = match2.replace('>>', '')

        # Current time conversions specified with ct: ...
        if match2.startswith('ct:'):
            result = self.format_current_time(match1, match2)

        # Datetime conversions specified with dt: ...
        elif match2.startswith('dt:'):
            result = self.format_datetime(match1, match2)

        # Number conversions specified with n: ...
        elif match2.startswith('n:'):
            result = self.format_number(match1, match2)

        else:
            result = f"{match1} {match2}"

        return result

    # =============================================================================
    def format_current_time(self, match1: str, match2: str) -> str:  # noqa
        """Format the current time based on announcement criteria.

        Creates a formatted version of the current time. Called when the format specifier is "ct:".

        Args:
            match1 (str): The original value string (unused for current time).
            match2 (str): The format specification string (e.g., "ct:%H:%M").

        Returns:
            str: The formatted current time string.
        """
        match2 = match2.replace('ct:', '')

        try:
            _validate_format_spec(match2, '.,%:-aAwdbBmyYHIpMSfzZjUWcxX ')
            match1 = dt.datetime.now()
            return f"{match1:{match2}}"

        except ValueError:
            self.logger.debug("Error: ", exc_info=True)
            return f"Unallowable datetime specifiers: {match1} {match2}"

    # =============================================================================
    def format_datetime(self, match1: str, match2: str) -> str:  # noqa
        """Format a datetime string based on announcement criteria.

        Formats a string using common Python datetime format specifiers. Called when the format specifier is "dt:".

        Args:
            match1 (str): The datetime value string to parse (or "now" for the current time).
            match2 (str): The format specification string (e.g., "dt:%A").

        Returns:
            str: The formatted datetime string.
        """
        match2 = match2.replace('dt:', '')

        try:
            _validate_format_spec(match2, '.,%:-aAwdbBmyYHIpMSfzZjUWcxX ')
            if match1 == 'now':
                match1 = dt.datetime.now()
            else:
                match1 = parser.parse(match1)
            return f"{match1:{match2}}"

        except ValueError:
            self.logger.debug("Error: ", exc_info=True)
            return f"Unallowable datetime specifiers: {match1} {match2}"

    # =============================================================================
    def format_number(self, match1: str, match2: str) -> str:  # noqa
        """Format a number based on announcement criteria.

        Formats a string using common Python numeric format specifiers. Called when the format specifier is "n:".

        Args:
            match1 (str): The numeric value string to format.
            match2 (str): The format specification string (e.g., "n:2" for 2 decimal places).

        Returns:
            str: The formatted number string.
        """
        match2 = match2.replace('n:', '')

        try:
            _validate_format_spec(match2, '0123456789')
            return f"{float(match1):0.{int(match2)}f}"

        except ValueError:
            self.logger.debug("Error: ", exc_info=True)
            return f"Unallowable numeric specifiers: {match1} {match2}"

    # =============================================================================
    @staticmethod
    def generator_announcement_list(fltr: str="", values_dict: indigo.Dict=None, type_id: str="", target_id: int=0) -> list:  # noqa
        """Generate a list of states for Indigo controls.

        Returns a list of states for the selected plugin device.

        Args:
            fltr (str): Optional filter string.
            values_dict (indigo.Dict): The dialog's current values.
            type_id (str): The device type identifier.
            target_id (int): The target device ID.

        Returns:
            list: List of (state_id, display_name) tuples.
        """
        try:
            announcement_id = int(values_dict['announcementDeviceToRefresh'])
            if announcement_id in indigo.devices:
                result = [
                    (state, state.replace("_", " "))
                    for state in indigo.devices[announcement_id].states
                    if 'onOffState' not in state
                ]
            else:
                result = [('value', 'Value')]

        # KeyError: no device chosen yet. ValueError: the device menu is set to 'None'.
        except (KeyError, ValueError):
            result = [('None', 'None')]

        return result

    # =============================================================================
    def generator_device_list(self, fltr: str="", values_dict: indigo.Dict=None, type_id: str="", target_id: int=0) -> list:  # noqa
        """Generate a list of plugin-owned devices.

        Returns a list of tuples in the form: [(ID, "Name"), ...].

        Args:
            fltr (str): Optional filter string.
            values_dict (indigo.Dict): The dialog's current values.
            type_id (str): The device type identifier.
            target_id (int): The target device ID.

        Returns:
            list: List of (device_id, device_name) tuples.
        """
        return self.Fogbert.deviceList(dev_filter='self')

    # =============================================================================
    def generator_dev_var(self, fltr: str="", values_dict: indigo.Dict=None, type_id: str="", target_id: int=0) -> list:  # noqa
        """Generate a list of Indigo devices and variables.

        Collects IDs and names for all Indigo devices and variables in the form: [(id, name), ...].

        Args:
            fltr (str): Optional filter string.
            values_dict (indigo.Dict): The dialog's current values.
            type_id (str): The device type identifier.
            target_id (int): The target device ID.

        Returns:
            list: List of (id, name) tuples for all devices and variables.
        """
        return self.Fogbert.deviceAndVariableList()

    # =============================================================================
    def generator_list(self, fltr: str="", values_dict: indigo.Dict=None, type_id: str="", target_id: int=0) -> list:  # noqa
        """Generate a list of configured announcements.

        Populates the announcement list based on the device's stored data. The source dict has the form::

            {'announcement ID': {'Announcement': "...", 'nextRefresh': "YYYY-MM-DD HH:MM:SS",
                                 'Name': "...", 'Refresh': "minutes"}}

        Args:
            fltr (str): Optional filter string.
            values_dict (indigo.Dict): The dialog's current values.
            type_id (str): The device type identifier.
            target_id (int): The target device ID.

        Returns:
            list: List of (announcement_id, announcement_name) tuples, sorted by name.
        """
        # Open the announcements file and load the contents
        infile = self.__announcement_file_read__()

        # Sort the dict and create a list of tuples for the device config list control.
        try:
            announcements = [(key, infile[target_id][key]['Name']) for key in infile[target_id]]
        except KeyError:
            announcements = []

        if len(announcements) > 0:
            announcements = sorted(announcements, key=lambda y: y[1])

        return announcements

    # =============================================================================
    def generator_state_or_value(self, fltr: str="", values_dict: indigo.Dict=None, type_id: str="", target_id: int=0) -> list:  # noqa
        """Return a list of device states or variable values for the selected device.

        Populates the relevant device states or variable value for a menu control.

        Args:
            fltr (str): Optional filter string.
            values_dict (indigo.Dict): The dialog's current values.
            type_id (str): The device type identifier.
            target_id (int): The target device ID.

        Returns:
            list: List of state or value options for the selected device/variable.
        """
        id_number = values_dict.get('devVarMenu', 'None')
        return self.Fogbert.generatorStateOrValue(dev_id=id_number)

    # =============================================================================
    def generator_substitutions(self, values_dict: indigo.Dict=None, type_id: str="", target_id: int=0) -> indigo.Dict:  # noqa
        """Generate an Indigo substitution string.

        Callback for the Substitution Generator that creates the Indigo substitution construct.

        Args:
            values_dict (indigo.Dict): The dialog's current values.
            type_id (str): The device type identifier.
            target_id (int): The target device ID.

        Returns:
            indigo.Dict: The updated values dict with the generated substitution string.
        """
        dev_var_id    = values_dict['devVarMenu']
        dev_var_value = values_dict['generator_state_or_value']

        try:
            if int(values_dict['devVarMenu']) in indigo.devices:
                values_dict['subGeneratorResult'] = f"%%d:{dev_var_id}:{dev_var_value}%%"

            else:
                values_dict['subGeneratorResult'] = f"%%v:{dev_var_id}%%"

            values_dict['devVarMenu'] = ''
            values_dict['generator_state_or_value'] = ''

            return values_dict

        except ValueError:
            self.logger.warning("Please select a device or variable before generating a substitution.")
            return values_dict

    # =============================================================================
    def generator_time(self, fltr: str="", values_dict: indigo.Dict=None, type_id: str="", target_id: int=0) -> list:  # noqa
        """Generate a list of hours for plugin control menus.

        Creates a list of times for use in salutation settings: [(0, "00:00"), (1, "01:00"), ...].

        Args:
            fltr (str): Optional filter string.
            values_dict (indigo.Dict): The dialog's current values.
            type_id (str): The device type identifier.
            target_id (int): The target device ID.

        Returns:
            list: List of (hour_int, "HH:00") tuples for each hour of the day.
        """
        # return [(hour, f"{hour:02.0f}:00") for hour in range(0, 24)]
        return self.Fogbert.time_list()

    # =============================================================================
    def initialize_announcements_file(self) -> None:
        """Audit the default announcements file.

        Determines whether the announcement file exists and is in the proper location, migrating it from the old
        location if necessary, or creating a new empty file if it doesn't exist.
        """
        working_directory = f"{os.path.expanduser('~')}/Announcements Plugin/"
        old_file          = f"{working_directory}announcements.txt"

        # If it exists under the old location, move it over.
        if os.path.isfile(old_file):
            os.rename(old_file, self.announcements_file)
            self.sleep(1)
            shutil.rmtree(path=working_directory, ignore_errors=True)

        # If there's no file at all, lets establish a new empty Announcements dict.
        if not os.path.isfile(self.announcements_file):
            self.logger.warning(
                "Announcements file not found. Creating a placeholder file. If a configured announcements device "
                "should be present, reach out for assistance or consult server back-up files."
            )
            self.__announcement_file_write__({})
            self.sleep(1)

    # =============================================================================
    def log_plugin_environment(self, action: indigo.actionGroup=None) -> None:  # noqa
        """Log plugin environment information when "Display Plugin Information" is selected from the plugin menu."""
        self.Fogbert.pluginEnvironment()

    # =============================================================================
    def report_an_issue(self) -> None:
        """Open the GitHub issues page in the default browser."""
        self.browser_open("https://github.com/DaveL17/Announcements/issues")

    # =============================================================================
    def refresh_fields(self, fltr: str="", type_id: str="", target_id: int=0) -> None:  # noqa
        """Dummy callback to force dynamic control refreshes.

        Used solely to fire other actions that require a callback. Performs no other function.

        Args:
            fltr (str): Optional filter string.
            type_id (str): The device type identifier.
            target_id (int): The target device ID.
        """
        self.logger.debug("refresh_fields()")

    # =============================================================================
    def substitution_regex(self, announcement: str) -> str:
        """Apply regex formatting substitutions to an announcement string.

        The only possible matches are expressly listed in the pattern. Currently supported specifiers: ct:, dt:, n:.

        Args:
            announcement (str): The announcement string to be parsed.

        Returns:
            str: The announcement string with all formatting substitutions applied.
        """
        return re.sub(r'(<<.*?), *(((ct)|(dt)|(n)):.*?>>)', self.format_digits, announcement)
