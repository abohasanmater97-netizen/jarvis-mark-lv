"""Read the optional Windows thermal zone without sharing COM proxies across threads."""
import sys

# Import on the main thread before starting the sampler. pywin32 automatically
# initialises its importing thread. Each worker owns its own balanced apartment.
if sys.platform == "win32":
    try:
        import pythoncom
    except ImportError:
        pythoncom = None
else:
    pythoncom = None


def _sample():
    import win32com.client

    # Keep proxies local to this call. Do not retain a WMI object in a global
    # cache where another thread might release it at interpreter shutdown.
    service = win32com.client.GetObject(r"winmgmts:\\.\root\wmi")
    for zone in service.ExecQuery("SELECT CurrentTemperature FROM MSAcpi_ThermalZoneTemperature"):
        return float(zone.CurrentTemperature) / 10 - 273.15
    return -1.0


def temperature():
    if pythoncom is None:
        return -1.0
    initialised = False
    try:
        try:
            pythoncom.CoInitializeEx(pythoncom.COINIT_MULTITHREADED)
            initialised = True
        except pythoncom.com_error as exc:
            if exc.hresult != -2147417850:  # RPC_E_CHANGED_MODE, already in an STA
                return -1.0
        return _sample()
    except Exception:  # noqa: BLE001 - hardware and security policy may omit the WMI namespace
        return -1.0
    finally:
        if initialised:
            pythoncom.CoUninitialize()
