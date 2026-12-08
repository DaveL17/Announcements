"""
Shared test helpers for the Announcements plugin test suite.
"""

import json
import os
import tempfile


def make_announcements_file(data: dict = None) -> tuple[tempfile.TemporaryDirectory, str]:
    """Create a temporary announcements JSON file with provided data.

    Args:
        data: Announcements data to write. If None, a default single-device fixture is used.

    Returns:
        Tuple of (TemporaryDirectory, absolute_file_path). Caller must call tmp.cleanup()
        in tearDown to remove the temp directory.
    """
    if data is None:
        data = {
            12345: {
                1: {
                    "Name": "Test Announcement",
                    "Announcement": "Hello world",
                    "Refresh": "15",
                    "nextRefresh": "2025-01-01 00:00:00",
                }
            }
        }
    tmp = tempfile.TemporaryDirectory()
    path = os.path.join(tmp.name, "announcements.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)
    return tmp, path
