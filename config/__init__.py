"""Native operating system helpers used by the bundled actions."""
import platform


def get_os():
    return {"Windows": "windows", "Darwin": "mac", "Linux": "linux"}.get(
        platform.system(), platform.system().lower()
    )


def is_windows():
    return get_os() == "windows"


def is_mac():
    return get_os() == "mac"


def is_linux():
    return get_os() == "linux"
