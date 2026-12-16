"""Start or restore the JARVIS desktop on Windows sign-in and unlock."""
from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IDENTITY = hashlib.sha256(str(ROOT).casefold().encode("utf-8")).hexdigest()[:20]
TASK_NAME = f"JARVIS Desktop {IDENTITY[:8]}"
_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def show_existing_dashboard():
    import psutil
    import pywintypes
    import win32con
    import win32gui
    import win32process

    path = str(ROOT / "main.py").casefold()
    windows = []

    def find(handle, _):
        if not win32gui.GetWindowText(handle).endswith(" — MARK LV"):
            return True
        try:
            process = psutil.Process(win32process.GetWindowThreadProcessId(handle)[1])
            if any(argument.casefold() == path for argument in process.cmdline()):
                windows.append(handle)
        except psutil.Error:
            pass
        return True

    win32gui.EnumWindows(find, None)
    for handle in windows:
        try:
            if win32gui.IsIconic(handle):
                win32gui.ShowWindow(handle, win32con.SW_RESTORE)
            elif not win32gui.IsWindowVisible(handle):
                win32gui.ShowWindow(handle, win32con.SW_SHOW)
            win32gui.SetForegroundWindow(handle)
        except pywintypes.error:
            continue


def _scheduler(operation):
    import pythoncom
    import win32com.client

    pythoncom.CoInitialize()
    service = None
    try:
        service = win32com.client.Dispatch("Schedule.Service")
        service.Connect()
        return operation(service, service.GetFolder("\\"))
    finally:
        del service
        pythoncom.CoUninitialize()


def _task(folder):
    import pywintypes

    try:
        return folder.GetTask(TASK_NAME)
    except pywintypes.com_error as exc:
        if exc.hresult not in {-2147024894, -2147024893}:
            raise
        return None


def _legacy_entry(remove=False):
    import winreg

    access = winreg.KEY_QUERY_VALUE | (winreg.KEY_SET_VALUE if remove else 0)
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, access) as key:
            value, _ = winreg.QueryValueEx(key, "JARVIS_AI")
            owned = str(ROOT).casefold() in value.casefold()
            if owned and remove:
                winreg.DeleteValue(key, "JARVIS_AI")
            return owned
    except FileNotFoundError:
        return False


def enabled():
    def read(_, folder):
        task = _task(folder)
        return bool(task.Enabled) if task is not None else _legacy_entry()

    return _scheduler(read)


def _user_sid():
    import win32api
    import win32con
    import win32security

    token = win32security.OpenProcessToken(win32api.GetCurrentProcess(), win32con.TOKEN_QUERY)
    try:
        sid = win32security.GetTokenInformation(token, win32security.TokenUser)[0]
        return win32security.ConvertSidToStringSid(sid)
    finally:
        token.Close()


def configure(value):
    def apply(service, folder):
        if not value:
            if _task(folder) is not None:
                folder.DeleteTask(TASK_NAME, 0)
        else:
            sid = _user_sid()
            task = service.NewTask(0)
            task.RegistrationInfo.Description = "Open JARVIS at sign-in and restore it when this Windows session unlocks."
            task.Principal.UserId = sid
            task.Principal.LogonType = 3  # Interactive token
            logon = task.Triggers.Create(9)
            logon.UserId = sid
            unlock = task.Triggers.Create(11)
            unlock.StateChange = 8  # Session unlock
            unlock.UserId = sid
            task.Settings.MultipleInstances = 0  # Let a trigger restore the existing launcher.
            task.Settings.ExecutionTimeLimit = "PT0S"
            task.Settings.DisallowStartIfOnBatteries = False
            task.Settings.StopIfGoingOnBatteries = False
            launch = task.Actions.Create(0)
            executable = Path(sys.executable).with_name("pythonw.exe")
            launch.Path = str(executable if executable.is_file() else sys.executable)
            launch.Arguments = subprocess.list2cmdline([str(ROOT / "launch_jarvis.py"), "--remote", "--show-existing"])
            launch.WorkingDirectory = str(ROOT)
            folder.RegisterTaskDefinition(TASK_NAME, task, 6, sid, None, 3, "")

    _scheduler(apply)
    _legacy_entry(remove=True)
