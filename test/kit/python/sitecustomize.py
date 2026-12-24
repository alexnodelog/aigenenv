"""Loaded by every Python started inside the Windows fence (PYTHONPATH points at this folder).

tempfile and pytest create folders with mode 0o700. On Windows, Python turns that into its own
access list, and the fence refuses to create such a folder. Then the folder is created with the
access list of its parent instead, which the fence already limits.
"""

import os
import sys

OWNER_ONLY = 0o700


def _with_fallback(create):
    def mkdir(path, mode=0o777, *, dir_fd=None):
        try:
            create(path, mode, dir_fd=dir_fd)
        except PermissionError:
            if mode != OWNER_ONLY:
                raise
            create(path, dir_fd=dir_fd)

    return mkdir


if sys.platform == "win32":
    os.mkdir = _with_fallback(os.mkdir)
