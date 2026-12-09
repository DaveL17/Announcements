"""
Unit tests for the Announcements plugin.
"""

from tests.shared import APIBase
from tests.shared.utils import run_host_script
from tests import helpers
import datetime as dt
import httpx
import json
import re
import sys
import textwrap
from unittest.mock import MagicMock, patch
import dotenv
import os
dotenv.load_dotenv(os.path.join(os.path.dirname(__file__), '.env'))

PLUGIN_ID     = os.getenv("PLUGIN_ID")
DEVICE_FOLDER = int(os.getenv("DEVICE_FOLDER", 0))
import tests.shared.classes  # noqa


APIBase.__test__ = (
    False  # prevent pytest from collecting the abstract base class directly
)

_indigo_mock = MagicMock()
_indigo_mock.PluginBase = object
sys.modules.setdefault("indigo", _indigo_mock)
import plugin  # noqa


class TestActions(APIBase):
    """Unit tests for the Announcements plugin."""

    __test__ = True

    @classmethod
    def setUpClass(cls):
        """Set up class-level fixtures by delegating to the base class."""
        super().setUpClass()

    def test_refresh_all_announcements_action(self):
        """Verify that a basic host script execution returns a result."""
        script = textwrap.dedent(f"""\
            try:
                indigo.actionGroup.execute({os.getenv('ACTION_GROUP_REFRESH_ALL_ANNOUNCEMENTS')})
                return True
            except:
                return False
            """)
        result = run_host_script(script)
        self.assertTrue(result, "The refresh all action group was not executed successfully.")

    def test_refresh_announcement_action(self):
        """Verify that a basic host script execution returns a result."""
        script = textwrap.dedent(f"""\
            try:
                indigo.actionGroup.execute({os.getenv('ACTION_GROUP_REFRESH_ANNOUNCEMENT')})
                return True
            except:
                return False
            """)
        result = run_host_script(script)
        self.assertTrue(result, "The refresh announcement action group was not executed successfully.")

    def test_speak_announcement_action(self):
        """Verify that a basic host script execution returns a result."""
        script = textwrap.dedent(f"""\
            try:
                indigo.actionGroup.execute({os.getenv('ACTION_GROUP_SPEAK_ANNOUNCEMENT')})
                return True
            except:
                return False
            """)
        result = run_host_script(script)
        self.assertTrue(result, "The speak announcement action group was not executed successfully.")

    def test_speak_announcement_trigger(self):
        """Verify that a basic host script execution returns a result."""
        script = textwrap.dedent(f"""\
            try:
                indigo.actionGroup.execute({os.getenv('TRIGGER_SPEAK_ANNOUNCEMENT')})
                return True
            except:
                return False
            """)
        result = run_host_script(script)
        self.assertTrue(result, "The speak announcement trigger was not executed successfully.")


class TestMenuItems(APIBase):

    __test__ = True

    @classmethod
    def setUpClass(cls):
        """Set up class-level fixtures by delegating to the base class."""
        super().setUpClass()

    @staticmethod
    def _execute_action(action_id: str) -> bool | httpx.Response:
        """Post a plugin.executeAction command to the Indigo Web Server API.

        Args:
            action_id (str): The Indigo action ID to execute.

        Returns:
            bool | httpx.Response: The HTTP response, or False if the request failed.
        """
        try:
            message = {
                "id": "test-plugin-menu-item",
                "message": "plugin.executeAction",
                "pluginId": os.getenv("PLUGIN_ID"),
                "actionId": action_id,
            }
            url = f"{os.getenv('URL_PREFIX')}/v2/api/command/?api-key={os.getenv('GOOD_API_KEY')}"
            return httpx.post(url, json=message, verify=False)
        except Exception as e:
            print(f"API Error {e}")
            return False

    def test_refresh_announcement(self):
        """Verify that a call to `refreshAllAnnouncementsForce` fires the intended action.

        Simulates the user selecting the 'Refresh Announcements' menu item.
        """
        result = self._execute_action("refreshAllAnnouncementsForce")
        self.assertEqual(result.status_code, 200, "The menu item call was not successful.")

    def test_disable_all_plugin_devices(self):
        """Verify that a call to `comms_kill_all` fires the intended action.

        Simulates the user selecting the 'Disable All Plugin Devices' menu item.
        """
        result = self._execute_action("disableAllPluginDevices")
        self.assertEqual(result.status_code, 200, "The menu item call was not successful.")

    def test_enable_all_plugin_devices(self):
        """Verify that a call to `comms_unkill_all` fires the intended action.

        Simulates the user selecting the 'Enable All Plugin Devices' menu item.
        """
        result = self._execute_action("enableAllPluginDevices")
        self.assertEqual(result.status_code, 200, "The menu item call was not successful.")

    def test_log_plugin_information(self):
        """Verify that a call to `log_plugin_environment` fires the intended action.

        Simulates the user selecting the 'Display Plugin Information' menu item.
        """
        result = self._execute_action("displayPluginInformation")
        self.assertEqual(result.status_code, 200, "The menu item call was not successful.")


class TestValidateDeviceConfigUi(APIBase):
    """Unit tests for the validate_device_config_ui method."""

    __test__ = True

    @classmethod
    def setUpClass(cls):
        """Set up class-level fixtures by delegating to the base class."""
        super().setUpClass()
        cls.mock_self     = MagicMock()
        cls.mock_self.logger = MagicMock()
        cls.mock_self.announcement_update_states = MagicMock()

    def setUp(self):
        # indigo.Dict() must return a trackable dict so that len(error_msg_dict) > 0
        # works correctly both inside and outside the Indigo host process.
        self._dict_patcher = patch.object(sys.modules['indigo'], 'Dict', dict)
        self._dict_patcher.start()

    def tearDown(self):
        self._dict_patcher.stop()
        super().tearDown()

    def _valid_values(self) -> dict:
        """Return a fully populated valid salutationsDevice values dict."""
        return {
            'morningStart':       '5',
            'morningMessageIn':   'Good morning',
            'morningMessageOut':  'Have a great morning',
            'afternoonStart':     '12',
            'afternoonMessageIn': 'Good afternoon',
            'afternoonMessageOut': 'Have a great afternoon',
            'eveningStart':       '17',
            'eveningMessageIn':   'Good evening',
            'eveningMessageOut':  'Have a great evening',
            'nightStart':         '22',
            'nightMessageIn':     'Good night',
            'nightMessageOut':    'Have a great night',
        }

    def test_valid_salutations_passes(self):
        """Verify that a fully valid salutations config returns True."""
        result = plugin.Plugin.validate_device_config_ui(
            self.mock_self, self._valid_values(), 'salutationsDevice', 0
        )
        self.assertTrue(result[0])

    def test_announcements_device_always_passes(self):
        """Verify that announcementsDevice validation always returns True."""
        result = plugin.Plugin.validate_device_config_ui(
            self.mock_self, {}, 'announcementsDevice', 0
        )
        self.assertTrue(result[0])

    def test_time_order_invalid(self):
        """Verify that out-of-order start times fail validation."""
        values = self._valid_values()
        values['afternoonStart'] = '3'  # less than morningStart=5
        result = plugin.Plugin.validate_device_config_ui(
            self.mock_self, values, 'salutationsDevice', 0
        )
        self.assertFalse(result[0])
        for key in ('morningStart', 'afternoonStart', 'eveningStart', 'nightStart'):
            self.assertIn(key, result[2])

    def test_empty_message_field_fails(self):
        """Verify that an empty message string fails validation."""
        values = self._valid_values()
        values['morningMessageIn'] = ''
        result = plugin.Plugin.validate_device_config_ui(
            self.mock_self, values, 'salutationsDevice', 0
        )
        self.assertFalse(result[0])
        self.assertIn('morningMessageIn', result[2])

    def test_whitespace_only_message_field_fails(self):
        """Verify that a whitespace-only message string fails validation."""
        values = self._valid_values()
        values['eveningMessageOut'] = '   '
        result = plugin.Plugin.validate_device_config_ui(
            self.mock_self, values, 'salutationsDevice', 0
        )
        self.assertFalse(result[0])
        self.assertIn('eveningMessageOut', result[2])

    def test_all_empty_message_fields_fail(self):
        """Verify that all eight message fields are checked for emptiness."""
        message_fields = (
            'morningMessageIn',   'morningMessageOut',
            'afternoonMessageIn', 'afternoonMessageOut',
            'eveningMessageIn',   'eveningMessageOut',
            'nightMessageIn',     'nightMessageOut',
        )
        for field in message_fields:
            with self.subTest(field=field):
                values = self._valid_values()
                values[field] = ''
                result = plugin.Plugin.validate_device_config_ui(
                    self.mock_self, values, 'salutationsDevice', 0
                )
                self.assertFalse(result[0])
                self.assertIn(field, result[2])


class TestAnnouncementCreateId(APIBase):
    """Unit tests for the announcement_create_id method."""

    __test__ = True

    @classmethod
    def setUpClass(cls):
        """Set up class-level fixtures by delegating to the base class."""
        super().setUpClass()

    def test_announcement_create_id_returns_int(self):
        """Verify that announcement_create_id returns an integer."""
        result = plugin.Plugin.announcement_create_id({})
        self.assertIsInstance(result, int)
        self.assertGreater(result, 0, "Returned an ID that was not greater than zero.")

    def test_announcement_create_id_not_in_dict(self):
        """Verify that the returned ID is not already a key in the dict."""
        temp_dict = {}
        result = plugin.Plugin.announcement_create_id(temp_dict)
        self.assertNotIn(result, temp_dict)

    def test_announcement_create_id_avoids_collision(self):
        """Verify that announcement_create_id produces a unique ID when a collision exists."""
        first_id = plugin.Plugin.announcement_create_id({})
        temp_dict = {first_id: "taken"}
        result = plugin.Plugin.announcement_create_id(temp_dict)
        self.assertNotIn(result, temp_dict)
        self.assertNotEqual(result, first_id, "Returned the same ID as the colliding key.")


class TestFormatDigits(APIBase):
    """Unit tests for the format_digits method."""

    __test__ = True

    @classmethod
    def setUpClass(cls):
        """Set up class-level fixtures including a mock plugin instance with bound formatter methods."""
        super().setUpClass()
        cls.mock_self = MagicMock()
        cls.mock_self.logger = MagicMock()
        cls.mock_self.format_current_time = (
            lambda m1, m2: plugin.Plugin.format_current_time(cls.mock_self, m1, m2)
        )
        cls.mock_self.format_datetime = lambda m1, m2: plugin.Plugin.format_datetime(
            cls.mock_self, m1, m2
        )
        cls.mock_self.format_number = lambda m1, m2: plugin.Plugin.format_number(
            cls.mock_self, m1, m2
        )

    def _format_digits(self, announcement: str) -> str:
        """Run format_digits via re.sub using the real regex pattern.

        Args:
            announcement (str): The announcement string containing substitution patterns.

        Returns:
            str: The announcement string with all formatting substitutions applied.
        """
        regex_pattern = r"(<<.*?), *(((ct)|(dt)|(n)):.*?>>)"
        return re.sub(
            regex_pattern,
            lambda m: plugin.Plugin.format_digits(self.mock_self, m),
            announcement,
        )

    def test_format_digits_number(self):
        """Verify numeric formatting at various decimal precisions."""
        self.assertEqual(self._format_digits("<<123.45, n:0>>"), "123")
        self.assertEqual(self._format_digits("<<123.45, n:1>>"), "123.5")
        self.assertEqual(self._format_digits("<<123.45, n:2>>"), "123.45")
        self.assertEqual(self._format_digits("<<123.45, n:3>>"), "123.450")

    def test_format_digits_number_negative(self):
        """Verify numeric formatting works correctly for negative numbers."""
        self.assertEqual(self._format_digits("<<-5.0, n:1>>"), "-5.0")
        self.assertEqual(self._format_digits("<<-5.0, n:0>>"), "-5")

    def test_format_digits_number_zero(self):
        """Verify numeric formatting works correctly for zero."""
        self.assertEqual(self._format_digits("<<0, n:2>>"), "0.00")

    def test_format_digits_number_invalid_specifier(self):
        """Verify that an invalid numeric specifier returns the error string."""
        result = self._format_digits("<<123.45, n:z>>")
        self.assertIn("Unallowable", result)

    def test_format_digits_datetime(self):
        """Verify datetime and current-time formatting using dt: and ct: specifiers."""
        self.assertEqual(
            self._format_digits("<<2019-06-21 09:01:14.974913, dt:%A>>"), "Friday"
        )
        self.assertEqual(
            self._format_digits("<<2019-06-21 09:01:14.974913, dt:%m-%d>>"), "06-21"
        )
        self.assertEqual(
            self._format_digits("<<2019-06-21 09:01:14.974913, dt:%H:%M>>"), "09:01"
        )

    def test_format_digits_datetime_invalid_specifier(self):
        """Verify that an invalid datetime specifier returns the error string."""
        result = self._format_digits("<<2019-06-21 09:01:14.974913, dt:!invalid>>")
        self.assertIn("Unallowable", result)

    def test_format_digits_current_time(self):
        """Verify ct: specifier returns the current time, ignoring match1."""
        now = dt.datetime.now()
        result_hm  = self._format_digits(f"<<{now}, ct:%H:%M>>")
        result_year = self._format_digits("<<ignored-value, ct:%Y>>")
        self.assertEqual(result_hm, now.strftime("%H:%M"))
        self.assertEqual(result_year, dt.datetime.now().strftime("%Y"))

    def test_format_digits_current_time_invalid_specifier(self):
        """Verify that an invalid ct: specifier returns the error string."""
        result = self._format_digits("<<now, ct:!invalid>>")
        self.assertIn("Unallowable", result)

    def test_format_digits_fallback(self):
        """Verify that an unrecognized specifier returns the raw value and specifier joined."""
        regex_pattern = r"(<<.*?), *(((ct)|(dt)|(n)|(\w+)):.*?>>)"
        result = re.sub(
            regex_pattern,
            lambda m: plugin.Plugin.format_digits(self.mock_self, m),
            "<<somevalue, xx:something>>",
        )
        self.assertEqual(result, "somevalue xx:something")

    def test_format_digits_number_non_numeric_value(self):
        """Verify that a valid specifier but non-numeric value returns the error string."""
        result = self._format_digits("<<abc, n:2>>")
        self.assertIn("Unallowable", result)

    def test_format_digits_datetime_malformed_value(self):
        """Verify that a valid specifier but unparseable datetime value returns the error string."""
        result = self._format_digits("<<not-a-real-date, dt:%Y>>")
        self.assertIn("Unallowable", result)


class TestFormatSpec(APIBase):
    """Unit tests for the module-level _validate_format_spec function."""

    __test__ = True

    @classmethod
    def setUpClass(cls):
        """Set up class-level fixtures by delegating to the base class."""
        super().setUpClass()

    def test_valid_datetime_spec_does_not_raise(self):
        """Valid datetime characters should not raise ValueError."""
        try:
            plugin._validate_format_spec('%H:%M', '.,%:-aAwdbBmyYHIpMSfzZjUWcxX ')
        except ValueError:
            self.fail("_validate_format_spec raised ValueError for a valid datetime spec")

    def test_invalid_datetime_spec_raises(self):
        """A character not in the datetime allowlist should raise ValueError."""
        with self.assertRaises(ValueError):
            plugin._validate_format_spec('!invalid', '.,%:-aAwdbBmyYHIpMSfzZjUWcxX ')

    def test_valid_number_spec_does_not_raise(self):
        """Valid digit characters should not raise ValueError."""
        try:
            plugin._validate_format_spec('2', '0123456789')
        except ValueError:
            self.fail("_validate_format_spec raised ValueError for a valid number spec")

    def test_invalid_number_spec_raises(self):
        """A non-digit character in a number spec should raise ValueError."""
        with self.assertRaises(ValueError):
            plugin._validate_format_spec('z', '0123456789')

    def test_empty_spec_does_not_raise(self):
        """An empty spec string should not raise ValueError (nothing to validate)."""
        try:
            plugin._validate_format_spec('', '0123456789')
        except ValueError:
            self.fail("_validate_format_spec raised ValueError for an empty spec")


class TestAnnouncementFileIO(APIBase):
    """Unit tests for __announcement_file_read__ and __announcement_file_write__."""

    __test__ = True

    DEV_ID = 12345

    @classmethod
    def setUpClass(cls):
        """Set up class-level fixtures by delegating to the base class."""
        super().setUpClass()

    def setUp(self):
        self.mock_self = MagicMock()
        self.mock_self.logger = MagicMock()
        self._tmp, self.mock_self.announcements_file = helpers.make_announcements_file()

    def tearDown(self):
        self._tmp.cleanup()

    def test_write_returns_true(self):
        """__announcement_file_write__ should return True on success."""
        result = plugin.Plugin.__announcement_file_write__(self.mock_self, {})
        self.assertTrue(result)

    def test_round_trip_preserves_content(self):
        """Write then read should return equivalent data with int keys at both levels."""
        original = {99: {"1": {"Name": "Hello", "Announcement": "World", "Refresh": "5", "nextRefresh": "..."}}}
        plugin.Plugin.__announcement_file_write__(self.mock_self, original)
        result = plugin.Plugin.__announcement_file_read__(self.mock_self)
        self.assertIn(99, result)
        self.assertEqual(result[99][1]["Name"], "Hello")

    def test_read_converts_outer_keys_to_int(self):
        """Device ID keys (outer level) should be ints after reading from JSON."""
        data = {12345: {"1": {"Name": "Test", "Announcement": "Hi", "Refresh": "15", "nextRefresh": "..."}}}
        plugin.Plugin.__announcement_file_write__(self.mock_self, data)
        result = plugin.Plugin.__announcement_file_read__(self.mock_self)
        self.assertIn(12345, result)
        self.assertNotIn("12345", result)

    def test_read_inner_keys_converted_to_int(self):
        """Announcement ID keys (inner level) should be ints after reading from JSON."""
        data = {12345: {"1": {"Name": "Test", "Announcement": "Hi", "Refresh": "15", "nextRefresh": "..."}}}
        plugin.Plugin.__announcement_file_write__(self.mock_self, data)
        result = plugin.Plugin.__announcement_file_read__(self.mock_self)
        self.assertIn(1, result[12345])
        self.assertNotIn("1", result[12345])

    def test_read_missing_file_raises(self):
        """__announcement_file_read__ raises FileNotFoundError when the file is absent."""
        self.mock_self.announcements_file = "/nonexistent/path/announcements.json"
        with self.assertRaises(FileNotFoundError):
            plugin.Plugin.__announcement_file_read__(self.mock_self)

    def test_read_python_literal_fallback(self):
        """A Python-literal file (pre-JSON migration) should be parsed via ast.literal_eval."""
        with open(self.mock_self.announcements_file, 'w', encoding='utf-8') as f:
            f.write("{12345: {'1': {'Name': 'Legacy', 'Announcement': 'Old', 'Refresh': '10', 'nextRefresh': '...'}}}")
        result = plugin.Plugin.__announcement_file_read__(self.mock_self)
        self.assertIn(12345, result)
        self.assertEqual(result[12345][1]['Name'], 'Legacy')


class TestAnnouncementCRUD(APIBase):
    """Unit tests for announcement create/read/update/delete methods."""

    __test__ = True

    DEV_ID = 12345
    ANN_ID = 111

    @classmethod
    def setUpClass(cls):
        """Set up class-level fixtures by delegating to the base class."""
        super().setUpClass()

    def setUp(self):
        self.mock_self = MagicMock()
        self.mock_self.logger = MagicMock()
        # MagicMock raises AttributeError for dunder names; inject the static method directly.
        self.mock_self.__dict__['__clear_announcement_fields__'] = (
            plugin.Plugin.__clear_announcement_fields__
        )

    def _make_data(self) -> dict:
        return {
            self.DEV_ID: {
                self.ANN_ID: {
                    "Name": "My Announcement",
                    "Announcement": "Hello world",
                    "Refresh": "15",
                    "nextRefresh": "2025-01-01 00:00:00",
                }
            }
        }

    def test_delete_removes_announcement(self):
        """__announcement_delete__ should remove the selected announcement from the file."""
        data = self._make_data()
        self.mock_self.__announcement_file_read__ = MagicMock(return_value=data)
        self.mock_self.__announcement_file_write__ = MagicMock(return_value=True)
        values_dict = {'announcementList': str(self.ANN_ID)}
        plugin.Plugin.__announcement_delete__(self.mock_self, values_dict, '', self.DEV_ID)
        written = self.mock_self.__announcement_file_write__.call_args[0][0]
        self.assertNotIn(self.ANN_ID, written.get(self.DEV_ID, {}))

    def test_delete_no_op_when_list_empty(self):
        """__announcement_delete__ should return unchanged values_dict when nothing is selected."""
        self.mock_self.__announcement_file_read__ = MagicMock()
        values_dict = {'announcementList': ''}
        result = plugin.Plugin.__announcement_delete__(self.mock_self, values_dict, '', self.DEV_ID)
        self.mock_self.__announcement_file_read__.assert_not_called()
        self.assertIs(result, values_dict)

    def test_duplicate_creates_copy(self):
        """__announcement_duplicate__ should write a new entry with ' copy' appended to the name."""
        data = self._make_data()
        self.mock_self.__announcement_file_read__ = MagicMock(return_value=data)
        self.mock_self.__announcement_file_write__ = MagicMock(return_value=True)
        self.mock_self.announcement_create_id = MagicMock(return_value=999)
        values_dict = {'announcementList': str(self.ANN_ID)}
        plugin.Plugin.__announcement_duplicate__(self.mock_self, values_dict, '', self.DEV_ID)
        written = self.mock_self.__announcement_file_write__.call_args[0][0]
        self.assertIn(999, written[self.DEV_ID])
        self.assertIn('copy', written[self.DEV_ID][999]['Name'])

    def test_edit_populates_values_dict(self):
        """__announcement_edit__ should load the selected announcement into values_dict."""
        data = self._make_data()
        self.mock_self.__announcement_file_read__ = MagicMock(return_value=data)
        values_dict = {
            'announcementList':    str(self.ANN_ID),
            'announcementName':    '',
            'announcementRefresh': '',
            'announcementText':    '',
            'announcementIndex':   0,
            'editFlag':            False,
        }
        result = plugin.Plugin.__announcement_edit__(self.mock_self, values_dict, '', self.DEV_ID)
        self.assertEqual(result['announcementName'],    'My Announcement')
        self.assertEqual(result['announcementText'],    'Hello world')
        self.assertEqual(result['announcementRefresh'], '15')
        self.assertTrue(result['editFlag'])

    def _run_save(self, values_dict: dict) -> tuple:
        """Call __announcement_save__ with indigo.Dict patched to a real dict.

        indigo.Dict() must return a real dict so that error tracking (len > 0) works
        correctly in both live-Indigo and mock-only environments.
        """
        from unittest.mock import patch
        with patch.object(sys.modules['indigo'], 'Dict', dict):
            return plugin.Plugin.__announcement_save__(
                self.mock_self, values_dict, '', self.DEV_ID
            )

    def test_save_empty_name_fails(self):
        """__announcement_save__ should return an error dict when the name is empty."""
        self.mock_self.__announcement_file_read__ = MagicMock(return_value={self.DEV_ID: {}})
        values_dict = {
            'announcementName':    '',
            'announcementText':    'Some text',
            'announcementRefresh': '15',
            'editFlag':            False,
        }
        values_out, errors = self._run_save(values_dict)
        self.assertEqual(values_out['announcementName'], 'REQUIRED')
        self.assertIn('announcementName', errors)

    def test_save_name_starting_with_digit_fails(self):
        """__announcement_save__ should reject a name that starts with a digit."""
        self.mock_self.__announcement_file_read__ = MagicMock(return_value={self.DEV_ID: {}})
        values_dict = {
            'announcementName':    '1invalid',
            'announcementText':    'Some text',
            'announcementRefresh': '15',
            'editFlag':            False,
        }
        values_out, errors = self._run_save(values_dict)
        self.assertIn('announcementName', errors)

    def test_save_empty_text_fails(self):
        """__announcement_save__ should return an error dict when the announcement text is empty."""
        self.mock_self.__announcement_file_read__ = MagicMock(return_value={self.DEV_ID: {}})
        values_dict = {
            'announcementName':    'ValidName',
            'announcementText':    '',
            'announcementRefresh': '15',
            'editFlag':            False,
        }
        values_out, errors = self._run_save(values_dict)
        self.assertIn('announcementText', errors)

    def test_save_zero_refresh_fails(self):
        """__announcement_save__ should reject a refresh interval of zero."""
        self.mock_self.__announcement_file_read__ = MagicMock(return_value={self.DEV_ID: {}})
        values_dict = {
            'announcementName':    'ValidName',
            'announcementText':    'Some text',
            'announcementRefresh': '0',
            'editFlag':            False,
        }
        values_out, errors = self._run_save(values_dict)
        self.assertIn('announcementRefresh', errors)

    def test_save_non_numeric_refresh_fails(self):
        """__announcement_save__ should reject a non-numeric refresh interval."""
        self.mock_self.__announcement_file_read__ = MagicMock(return_value={self.DEV_ID: {}})
        values_dict = {
            'announcementName':    'ValidName',
            'announcementText':    'Some text',
            'announcementRefresh': 'abc',
            'editFlag':            False,
        }
        values_out, errors = self._run_save(values_dict)
        self.assertIn('announcementRefresh', errors)

    def test_save_edit_rejects_name_sharing_a_state_id(self):
        """Renaming to a name that differs from another only by space vs. underscore is refused."""
        data = self._make_data()
        data[self.DEV_ID][222] = {
            "Name": "Other", "Announcement": "Hi", "Refresh": "15", "nextRefresh": "2025-01-01 00:00:00"
        }
        self.mock_self.__announcement_file_read__ = MagicMock(return_value=data)
        self.mock_self.__announcement_file_write__ = MagicMock(return_value=True)
        values_dict = {
            'announcementName':    'My_Announcement',
            'announcementText':    'Some text',
            'announcementRefresh': '15',
            'announcementIndex':   222,
            'editFlag':            True,
        }
        _, errors = self._run_save(values_dict)
        self.assertIn('announcementName', errors)
        self.mock_self.__announcement_file_write__.assert_not_called()

    def test_save_new_name_sharing_a_state_id_is_made_unique(self):
        """A new announcement whose state id is taken gets ' X' appended, so the state ids stay distinct."""
        data = self._make_data()
        self.mock_self.__announcement_file_read__ = MagicMock(return_value=data)
        self.mock_self.__announcement_file_write__ = MagicMock(return_value=True)
        self.mock_self.announcement_create_id = MagicMock(return_value=999)
        values_dict = {
            'announcementName':    'My_Announcement',
            'announcementText':    'Some text',
            'announcementRefresh': '15',
            'announcementIndex':   0,
            'editFlag':            False,
        }
        self._run_save(values_dict)
        written = self.mock_self.__announcement_file_write__.call_args[0][0]
        self.assertEqual(written[self.DEV_ID][999]['Name'], 'My_Announcement X')

    def test_duplicate_twice_gives_distinct_names(self):
        """Duplicating an announcement whose copy already exists appends ' copy' again."""
        data = self._make_data()
        data[self.DEV_ID][222] = {
            "Name": "My Announcement copy", "Announcement": "Hi", "Refresh": "15", "nextRefresh": "2025-01-01 00:00:00"
        }
        self.mock_self.__announcement_file_read__ = MagicMock(return_value=data)
        self.mock_self.__announcement_file_write__ = MagicMock(return_value=True)
        self.mock_self.announcement_create_id = MagicMock(return_value=999)
        values_dict = {'announcementList': str(self.ANN_ID)}
        plugin.Plugin.__announcement_duplicate__(self.mock_self, values_dict, '', self.DEV_ID)
        written = self.mock_self.__announcement_file_write__.call_args[0][0]
        self.assertEqual(written[self.DEV_ID][999]['Name'], 'My Announcement copy copy')



class TestGeneratorList(APIBase):
    """Unit tests for the generator_list method."""

    __test__ = True

    @classmethod
    def setUpClass(cls):
        """Set up class-level fixtures by delegating to the base class."""
        super().setUpClass()

    def setUp(self):
        self.mock_self = MagicMock()
        self.mock_self.logger = MagicMock()

    def test_returns_sorted_tuples(self):
        """generator_list should return announcements sorted by name."""
        data = {
            100: {
                1: {'Name': 'Zebra', 'Announcement': 'Z', 'Refresh': '5', 'nextRefresh': '...'},
                2: {'Name': 'Apple', 'Announcement': 'A', 'Refresh': '5', 'nextRefresh': '...'},
            }
        }
        self.mock_self.__announcement_file_read__ = MagicMock(return_value=data)
        result = plugin.Plugin.generator_list(self.mock_self, target_id=100)
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0][1], 'Apple')
        self.assertEqual(result[1][1], 'Zebra')

    def test_unknown_device_returns_empty(self):
        """generator_list should return an empty list when target_id is not in the data."""
        data = {100: {1: {'Name': 'Test', 'Announcement': 'Hi', 'Refresh': '5', 'nextRefresh': '...'}}}
        self.mock_self.__announcement_file_read__ = MagicMock(return_value=data)
        result = plugin.Plugin.generator_list(self.mock_self, target_id=999)
        self.assertEqual(result, [])

    def test_empty_data_returns_empty(self):
        """generator_list should return an empty list when the file contains no entries."""
        self.mock_self.__announcement_file_read__ = MagicMock(return_value={})
        result = plugin.Plugin.generator_list(self.mock_self, target_id=100)
        self.assertEqual(result, [])

    def test_single_entry_not_sorted(self):
        """generator_list with one entry should return a single-element list."""
        data = {100: {1: {'Name': 'OnlyOne', 'Announcement': 'Hi', 'Refresh': '5', 'nextRefresh': '...'}}}
        self.mock_self.__announcement_file_read__ = MagicMock(return_value=data)
        result = plugin.Plugin.generator_list(self.mock_self, target_id=100)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0][1], 'OnlyOne')


class TestAnnouncementNameValidation(APIBase):
    """Unit tests for _is_valid_announcement_name (names become device state ids)."""

    __test__ = True

    def test_valid_names_pass(self):
        """Letters, digits, spaces and underscores after a leading letter are accepted."""
        for name in ('Morning', 'Good Morning', 'Report 2', 'Already_Underscored'):
            with self.subTest(name=name):
                self.assertTrue(plugin._is_valid_announcement_name(name))

    def test_invalid_names_fail(self):
        """Names that would make an illegal state id are rejected."""
        for name in ("Dave's Update", 'Temp-Outside', 'Report 5.30', 'Café', '1st', '_hidden', 'XMLThing', ''):
            with self.subTest(name=name):
                self.assertFalse(plugin._is_valid_announcement_name(name))

    def test_save_rejects_name_with_apostrophe(self):
        """__announcement_save__ returns an error for a name with an apostrophe and does not write the file."""
        mock_self = MagicMock()
        mock_self.__announcement_file_read__ = MagicMock(return_value={1: {}})
        mock_self.__announcement_file_write__ = MagicMock()
        values_dict = {
            'announcementName':    "Dave's Update",
            'announcementText':    'Some text',
            'announcementRefresh': '15',
            'editFlag':            False,
        }
        with patch.object(sys.modules['indigo'], 'Dict', dict):
            _, errors = plugin.Plugin.__announcement_save__(mock_self, values_dict, '', 1)
        self.assertIn('announcementName', errors)
        mock_self.__announcement_file_write__.assert_not_called()


class TestGetDeviceStateList(APIBase):
    """Unit tests for get_device_state_list."""

    __test__ = True

    def setUp(self):
        """Build a mock plugin whose cached device-type state list must not be mutated."""
        self.cached_states = [{'Key': 'onOffState'}]
        self.mock_self = MagicMock()
        self.mock_self.devicesTypeDict = {'announcementsDevice': {'States': self.cached_states}}
        self.mock_self.getDeviceStateDictForStringType = lambda key, trigger, ctrl: {'Key': key}

    def _dev(self, dev_id: int) -> MagicMock:
        dev = MagicMock()
        dev.id = dev_id
        dev.name = f"Device {dev_id}"
        dev.deviceTypeId = 'announcementsDevice'
        return dev

    def test_cached_list_not_mutated_and_states_do_not_leak(self):
        """Each device gets only its own states, and repeated calls do not accumulate duplicates."""
        self.mock_self.__announcement_file_read__ = MagicMock(return_value={
            1: {10: {'Name': 'Good Morning'}},
            2: {20: {'Name': 'Weather'}},
        })
        plugin.Plugin.get_device_state_list(self.mock_self, self._dev(1))
        plugin.Plugin.get_device_state_list(self.mock_self, self._dev(1))
        result = plugin.Plugin.get_device_state_list(self.mock_self, self._dev(2))
        self.assertEqual(self.cached_states, [{'Key': 'onOffState'}])
        self.assertEqual([s['Key'] for s in result], ['onOffState', 'Weather'])

    def test_invalid_name_skipped_with_warning(self):
        """An announcement saved with an unusable name is left out of the state list and a warning is logged."""
        self.mock_self.__announcement_file_read__ = MagicMock(return_value={
            1: {10: {'Name': "Dave's Update"}, 11: {'Name': 'Good Morning'}},
        })
        result = plugin.Plugin.get_device_state_list(self.mock_self, self._dev(1))
        self.assertEqual([s['Key'] for s in result], ['onOffState', 'Good_Morning'])
        self.mock_self.logger.warning.assert_called_once()


class TestActionNoneSelection(APIBase):
    """Selecting 'None' in an action's device menu must not raise, and must be refused on Save."""

    __test__ = True

    def test_generator_announcement_list_none_device(self):
        """generator_announcement_list returns the None placeholder when the device menu is 'None'."""
        result = plugin.Plugin.generator_announcement_list(values_dict={'announcementDeviceToRefresh': 'None'})
        self.assertEqual(result, [('None', 'None')])

    def _validate(self, type_id: str, values: dict) -> tuple:
        with patch.object(sys.modules['indigo'], 'Dict', dict):
            return plugin.Plugin.validate_action_config_ui(values, type_id, 0)

    def test_validate_refresh_action_rejects_none(self):
        """Save is refused, with both fields flagged, when device and announcement are 'None'."""
        result = self._validate(
            'refreshAnnouncementData', {'announcementDeviceToRefresh': 'None', 'announcementToRefresh': 'None'}
        )
        self.assertFalse(result[0])
        self.assertIn('announcementDeviceToRefresh', result[2])
        self.assertIn('announcementToRefresh', result[2])

    def test_validate_speak_action_rejects_empty_item(self):
        """Save is refused when a device is chosen but no item is (e.g., the device has no announcements)."""
        result = self._validate('announcement_speak', {'announcementDeviceToRefresh': '123', 'announcementToSpeak': ''})
        self.assertFalse(result[0])
        self.assertIn('announcementToSpeak', result[2])
        self.assertNotIn('announcementDeviceToRefresh', result[2])

    def test_validate_refresh_action_accepts_selection(self):
        """Save succeeds when both a device and an announcement are selected."""
        result = self._validate(
            'refreshAnnouncementData', {'announcementDeviceToRefresh': '123', 'announcementToRefresh': 'Dave'}
        )
        self.assertTrue(result[0])

    def test_validate_other_action_passes(self):
        """Actions without these menus are not validated."""
        self.assertTrue(self._validate('refreshAllAnnouncements', {})[0])

    def test_refresh_action_with_none_warns_and_does_nothing(self):
        """A saved action set to 'None' logs a warning and does not read or write the announcements file."""
        mock_self = MagicMock()
        # MagicMock doesn't auto-create dunder attributes; set them so the not-called asserts work.
        mock_self.__announcement_file_read__ = MagicMock()
        mock_self.__announcement_file_write__ = MagicMock()
        action = MagicMock()
        action.props = {'announcementDeviceToRefresh': 'None', 'announcementToRefresh': 'None'}
        plugin.Plugin.announcement_refresh_action(mock_self, action)
        mock_self.logger.warning.assert_called_once()
        mock_self.__announcement_file_read__.assert_not_called()
        mock_self.__announcement_file_write__.assert_not_called()

    def test_speak_action_with_none_warns(self):
        """A saved speak action set to 'None' logs a warning instead of raising."""
        mock_self = MagicMock()
        action = MagicMock()
        action.props = {'announcementDeviceToRefresh': 'None', 'announcementToSpeak': 'None'}
        plugin.Plugin.announcement_speak_action(mock_self, action)
        mock_self.logger.warning.assert_called_once()


class StrictFakeDevice:
    """A device fake that fails where Indigo fails.

    `updateStateOnServer` copies the real signature (read from a 2026.1 server), and both write methods raise on a
    state key the device doesn't declare, instead of accepting anything the way MagicMock does.
    """

    def __init__(self, dev_id: int, name: str, declared_states: dict, plugin_props: dict = None, enabled: bool = True):
        self.id = dev_id
        self.name = name
        self.enabled = enabled
        self.states = dict(declared_states)
        self.pluginProps = dict(plugin_props or {})
        self.writes = []  # one list of state dicts per write call

    def _check(self, key: str) -> None:
        if key not in self.states:
            raise KeyError(f"state key {key} not defined")

    def updateStateOnServer(self, key, value, decimalPlaces=-1, triggerEvents=True, clearErrorState=True,  # noqa
                            uiValue=None):
        self._check(key)
        self.states[key] = value
        self.writes.append([{'key': key, 'value': value}])

    def updateStatesOnServer(self, states_list: list):  # noqa
        for item in states_list:
            self._check(item['key'])
        for item in states_list:
            self.states[item['key']] = item['value']
        self.writes.append(list(states_list))


class TestUpdateAnnouncementsDevice(APIBase):
    """__update_announcements_device__ handles each entry on its own and skips needless onOffState writes."""

    __test__ = True

    def setUp(self):
        self.mock_self = MagicMock()
        self.mock_self.__process_announcement__ = MagicMock(side_effect=lambda text: f"processed {text}")
        self.dev = StrictFakeDevice(1, "Device 1", {'onOffState': True, 'Good': '', 'Bad': ''})

    def test_malformed_entry_does_not_drop_others(self):
        """A bad Refresh value skips that entry only; the good entry is written and its nextRefresh advanced."""
        announcements = {1: {
            10: {'Name': 'Bad', 'Announcement': 'b', 'Refresh': 'soon', 'nextRefresh': '2000-01-01 00:00:00'},
            11: {'Name': 'Good', 'Announcement': 'g', 'Refresh': '5', 'nextRefresh': '2000-01-01 00:00:00'},
        }}
        result = plugin.Plugin.__update_announcements_device__(self.mock_self, self.dev, announcements)
        self.assertEqual(self.dev.states['Good'], 'processed g')
        self.assertEqual(self.dev.states['Bad'], '')
        self.assertNotEqual(result[1][11]['nextRefresh'], '2000-01-01 00:00:00')
        self.assertEqual(result[1][10]['nextRefresh'], '2000-01-01 00:00:00')
        self.mock_self.logger.warning.assert_called_once()

    def test_entry_missing_keys_is_skipped(self):
        """An entry with no Name is skipped with a warning instead of aborting the device."""
        announcements = {1: {
            10: {'Announcement': 'x'},
            11: {'Name': 'Good', 'Announcement': 'g', 'Refresh': '5', 'nextRefresh': '2000-01-01 00:00:00'},
        }}
        plugin.Plugin.__update_announcements_device__(self.mock_self, self.dev, announcements)
        self.assertEqual(self.dev.states['Good'], 'processed g')
        self.mock_self.logger.warning.assert_called_once()

    def test_on_off_state_not_rewritten_when_already_true(self):
        """onOffState is left out of the write when it is already True."""
        announcements = {1: {
            11: {'Name': 'Good', 'Announcement': 'g', 'Refresh': '5', 'nextRefresh': '2000-01-01 00:00:00'},
        }}
        plugin.Plugin.__update_announcements_device__(self.mock_self, self.dev, announcements)
        self.assertEqual([[s['key'] for s in w] for w in self.dev.writes], [['Good']])

    def test_nothing_due_means_no_write(self):
        """When no announcement is due, the device is not written to at all."""
        announcements = {1: {
            11: {'Name': 'Good', 'Announcement': 'g', 'Refresh': '5', 'nextRefresh': '2999-01-01 00:00:00'},
        }}
        plugin.Plugin.__update_announcements_device__(self.mock_self, self.dev, announcements)
        self.assertEqual(self.dev.writes, [])


class TestUpdateSalutationsDevice(APIBase):
    """__update_salutations_device__ writes only when a value changes."""

    __test__ = True

    def test_second_pass_with_no_change_does_not_write(self):
        """The first pass writes intro/outro; an identical second pass writes nothing."""
        mock_self = MagicMock()
        props = {'morningStart': '0', 'afternoonStart': '1', 'eveningStart': '2', 'nightStart': '3'}
        dev = StrictFakeDevice(2, "Salutations", {'onOffState': True, 'intro': '', 'outro': ''}, props)
        plugin.Plugin.__update_salutations_device__(mock_self, dev)
        self.assertEqual(len(dev.writes), 1)
        self.assertNotIn('onOffState', [s['key'] for s in dev.writes[0]])
        plugin.Plugin.__update_salutations_device__(mock_self, dev)
        self.assertEqual(len(dev.writes), 1)

    def test_on_off_state_written_when_false(self):
        """onOffState is written when it is not already True, even if intro/outro are unchanged."""
        mock_self = MagicMock()
        props = {'morningStart': '0', 'afternoonStart': '1', 'eveningStart': '2', 'nightStart': '3'}
        dev = StrictFakeDevice(2, "Salutations", {'onOffState': True, 'intro': '', 'outro': ''}, props)
        plugin.Plugin.__update_salutations_device__(mock_self, dev)
        dev.states['onOffState'] = False
        plugin.Plugin.__update_salutations_device__(mock_self, dev)
        self.assertEqual([s['key'] for s in dev.writes[-1]], ['onOffState'])


class TestSpeakActionSources(APIBase):
    """announcement_speak_action tells a missing source apart from a missing state."""

    __test__ = True

    def _run(self, devices: dict, variables: dict, props: dict) -> tuple:
        mock_self = MagicMock()
        action = MagicMock()
        action.props = props
        indigo_mod = sys.modules['indigo']
        speak = MagicMock()
        with patch.object(indigo_mod, 'devices', devices, create=True), \
                patch.object(indigo_mod, 'variables', variables, create=True), \
                patch.object(indigo_mod.server, 'speak', speak):
            plugin.Plugin.announcement_speak_action(mock_self, action)
        return mock_self, speak

    def test_missing_state_warns_and_does_not_speak(self):
        """A device that lacks the chosen state gives a warning naming the announcement, and nothing is spoken."""
        dev = StrictFakeDevice(5, "Device 5", {'onOffState': True, 'Dave': 'hi'})
        mock_self, speak = self._run({5: dev}, {}, {'announcementDeviceToRefresh': '5', 'announcementToSpeak': 'Gone'})
        speak.assert_not_called()
        self.assertIn('has no announcement', mock_self.logger.warning.call_args[0][0])

    def test_deleted_source_warns_and_does_not_speak(self):
        """A source id that no longer exists gives a 'no longer exists' warning, and nothing is spoken."""
        mock_self, speak = self._run({}, {}, {'announcementDeviceToRefresh': '5', 'announcementToSpeak': 'Dave'})
        speak.assert_not_called()
        self.assertIn('no longer exists', mock_self.logger.warning.call_args[0][0])

    def test_valid_state_is_spoken(self):
        """A valid device state is spoken."""
        dev = StrictFakeDevice(5, "Device 5", {'onOffState': True, 'Dave': 'hi'})
        mock_self, speak = self._run({5: dev}, {}, {'announcementDeviceToRefresh': '5', 'announcementToSpeak': 'Dave'})
        speak.assert_called_once_with('hi', waitUntilDone=False)
        mock_self.logger.warning.assert_not_called()


class TestDeviceDialogEnableState(APIBase):
    """The device is disabled while its dialog is open and re-enabled when it closes."""

    __test__ = True

    def setUp(self):
        self.mock_self = MagicMock()
        self.mock_self._disabled_for_edit = set()
        self.indigo_mod = sys.modules['indigo']
        self.enable = MagicMock()

    def _open(self, devices: dict, dev_id: int) -> tuple:
        with patch.object(self.indigo_mod, 'devices', devices, create=True), \
                patch.object(self.indigo_mod.device, 'enable', self.enable), \
                patch.object(self.indigo_mod, 'Dict', dict):
            return plugin.Plugin.get_device_config_ui_values(self.mock_self, {}, 'announcementsDevice', dev_id)

    def test_new_device_is_not_disabled(self):
        """A new device (id 0) is not passed to indigo.device.enable, which raises for id 0."""
        result = self._open({}, 0)
        self.enable.assert_not_called()
        self.assertIsInstance(result, tuple)
        self.assertEqual(len(result), 2)

    def test_existing_device_disabled_then_reenabled_on_cancel(self):
        """An enabled device is disabled on open and re-enabled on Cancel."""
        dev = StrictFakeDevice(7, "Device 7", {'onOffState': True})
        self._open({7: dev}, 7)
        self.enable.assert_called_once_with(7, value=False)
        self.assertIn(7, self.mock_self._disabled_for_edit)
        with patch.object(self.indigo_mod.device, 'enable', self.enable):
            plugin.Plugin.closed_device_config_ui(self.mock_self, {}, True, 'announcementsDevice', 7)
        self.enable.assert_called_with(7, value=True)
        self.assertNotIn(7, self.mock_self._disabled_for_edit)

    def test_device_already_disabled_is_left_alone(self):
        """A device the user had disabled is not touched on open, so it is not re-enabled on close."""
        dev = StrictFakeDevice(7, "Device 7", {'onOffState': True}, enabled=False)
        self._open({7: dev}, 7)
        with patch.object(self.indigo_mod.device, 'enable', self.enable):
            plugin.Plugin.closed_device_config_ui(self.mock_self, {}, True, 'announcementsDevice', 7)
        self.enable.assert_not_called()
