"""BatteryHub text add-on for zapret-discord-youtube-2.0.0 with click-to-toggle."""

import ctypes
import ctypes.wintypes as wt
import json
import os
import sys
import threading
import time
import winreg

ICON_LOCK_OPEN = "E785"
ICON_LOCK_CLOSED = "E72E"
WIDGET_KEY = "status"
FOLDER_KEY = "zapret-status"

TARGET_PROCESSES = ("winws2.exe", "winws.exe")
SERVICE_NAME = "zapret"
SERVICE_REG_PATH = rf"SYSTEM\CurrentControlSet\Services\{SERVICE_NAME}"
STRATEGY_REG_VALUE = "zapret-discord-youtube"
ZAPRET_DIR = os.environ.get("ZAPRET_DIR", "").strip()
DEFAULT_BAT_CANDIDATES = ("general (ALT11).bat", "general.bat")

DEFAULT_INTERVAL = 2
VALID_INTERVALS = (1, 2, 5, 10)
DEFAULT_SHOW_MODE = 0

SETTINGS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "settings.ini")

# Hex RGB colors without '#' for BatteryHub text add-ons
COLOR_ON = "4CC38A"
COLOR_OFF = "E5484D"
COLOR_BUSY = "E5A84D"

# WinAPI constants
TH32CS_SNAPPROCESS = 0x00000002
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
SC_MANAGER_CONNECT = 0x0001
SERVICE_QUERY_STATUS = 0x0004
SERVICE_START = 0x0010
SERVICE_STOP = 0x0020
SERVICE_CONTROL_STOP = 0x00000001
SERVICE_STOPPED = 0x00000001
SERVICE_RUNNING = 0x00000004
ERROR_ACCESS_DENIED = 5
ERROR_SERVICE_DOES_NOT_EXIST = 1060
ERROR_SERVICE_ALREADY_RUNNING = 1056
ERROR_SERVICE_NOT_ACTIVE = 1062

SEE_MASK_NOCLOSEPROCESS = 0x00000040
SW_HIDE = 0


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wt.DWORD),
        ("cntUsage", wt.DWORD),
        ("th32ProcessID", wt.DWORD),
        ("th32DefaultHeapID", ctypes.c_size_t),
        ("th32ModuleID", wt.DWORD),
        ("cntThreads", wt.DWORD),
        ("th32ParentProcessID", wt.DWORD),
        ("pcPriClassBase", wt.LONG),
        ("dwFlags", wt.DWORD),
        ("szExeFile", wt.WCHAR * 260),
    ]


class SERVICE_STATUS(ctypes.Structure):
    _fields_ = [
        ("dwServiceType", wt.DWORD),
        ("dwCurrentState", wt.DWORD),
        ("dwControlsAccepted", wt.DWORD),
        ("dwWin32ExitCode", wt.DWORD),
        ("dwServiceSpecificExitCode", wt.DWORD),
        ("dwCheckPoint", wt.DWORD),
        ("dwWaitHint", wt.DWORD),
    ]


class SHELLEXECUTEINFOW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wt.DWORD),
        ("fMask", wt.ULONG),
        ("hwnd", wt.HWND),
        ("lpVerb", wt.LPCWSTR),
        ("lpFile", wt.LPCWSTR),
        ("lpParameters", wt.LPCWSTR),
        ("lpDirectory", wt.LPCWSTR),
        ("nShow", ctypes.c_int),
        ("hInstApp", wt.HINSTANCE),
        ("lpIDList", ctypes.c_void_p),
        ("lpClass", wt.LPCWSTR),
        ("hkeyClass", wt.HKEY),
        ("dwHotKey", wt.DWORD),
        ("hMonitor", wt.HANDLE),
        ("hProcess", wt.HANDLE),
    ]


WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.CreateToolhelp32Snapshot.argtypes = [wt.DWORD, wt.DWORD]
_kernel32.CreateToolhelp32Snapshot.restype = wt.HANDLE
_kernel32.Process32FirstW.argtypes = [wt.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
_kernel32.Process32FirstW.restype = wt.BOOL
_kernel32.Process32NextW.argtypes = [wt.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
_kernel32.Process32NextW.restype = wt.BOOL
_kernel32.WaitForSingleObject.argtypes = [wt.HANDLE, wt.DWORD]
_kernel32.WaitForSingleObject.restype = wt.DWORD
_kernel32.CloseHandle.argtypes = [wt.HANDLE]
_kernel32.CloseHandle.restype = wt.BOOL

_advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
_advapi32.OpenSCManagerW.argtypes = [wt.LPCWSTR, wt.LPCWSTR, wt.DWORD]
_advapi32.OpenSCManagerW.restype = wt.HANDLE
_advapi32.OpenServiceW.argtypes = [wt.HANDLE, wt.LPCWSTR, wt.DWORD]
_advapi32.OpenServiceW.restype = wt.HANDLE
_advapi32.QueryServiceStatus.argtypes = [wt.HANDLE, ctypes.POINTER(SERVICE_STATUS)]
_advapi32.QueryServiceStatus.restype = wt.BOOL
_advapi32.StartServiceW.argtypes = [wt.HANDLE, wt.DWORD, ctypes.POINTER(wt.LPCWSTR)]
_advapi32.StartServiceW.restype = wt.BOOL
_advapi32.ControlService.argtypes = [wt.HANDLE, wt.DWORD, ctypes.POINTER(SERVICE_STATUS)]
_advapi32.ControlService.restype = wt.BOOL
_advapi32.CloseServiceHandle.argtypes = [wt.HANDLE]
_advapi32.CloseServiceHandle.restype = wt.BOOL

_user32 = ctypes.WinDLL("user32", use_last_error=True)
_user32.EnumWindows.argtypes = [WNDENUMPROC, wt.LPARAM]
_user32.EnumWindows.restype = wt.BOOL
_user32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
_user32.GetWindowThreadProcessId.restype = wt.DWORD
_user32.GetWindowTextLengthW.argtypes = [wt.HWND]
_user32.GetWindowTextLengthW.restype = ctypes.c_int
_user32.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
_user32.GetWindowTextW.restype = ctypes.c_int

_shell32 = ctypes.WinDLL("shell32", use_last_error=True)
_shell32.ShellExecuteExW.argtypes = [ctypes.POINTER(SHELLEXECUTEINFOW)]
_shell32.ShellExecuteExW.restype = wt.BOOL


def _configure_stdio() -> None:
    """Force UTF-8 on stdin/stdout/stderr for BatteryHub pipes."""
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def _log_err(msg: str) -> None:
    """Write diagnostic message to stderr only."""
    try:
        sys.stderr.write(f"[zapret-status] {msg}\n")
        sys.stderr.flush()
    except OSError:
        pass


class SettingsStore:
    """Thread-safe key=value storage backed by settings.ini."""

    def __init__(self, path: str) -> None:
        self._path = path
        self._lock = threading.Lock()
        self._data: dict[str, str] = {}
        self._load()

    def _load(self) -> None:
        if not os.path.isfile(self._path):
            return
        try:
            with open(self._path, "r", encoding="utf-8", errors="replace") as fh:
                for raw in fh:
                    line = raw.rstrip("\r\n")
                    if not line or line.lstrip().startswith(("#", ";")) or "=" not in line:
                        continue
                    key, val = line.split("=", 1)
                    key = key.strip()
                    if key:
                        self._data[key] = val
        except OSError as exc:
            _log_err(f"failed to read settings.ini: {exc}")

    def _save_locked(self) -> None:
        tmp_path = f"{self._path}.tmp"
        try:
            with open(tmp_path, "w", encoding="utf-8", newline="\n") as fh:
                for key in sorted(self._data):
                    fh.write(f"{key}={self._data[key]}\n")
            os.replace(tmp_path, self._path)
        except OSError as exc:
            _log_err(f"failed to save settings.ini: {exc}")

    def apply_set(self, key: str, value: str) -> None:
        key = key.strip()
        if not key:
            return
        with self._lock:
            if value == "":
                self._data.pop(key, None)
            else:
                self._data[key] = value
            self._save_locked()

    def get_interval(self) -> float:
        with self._lock:
            raw = self._data.get("Interval")
        if raw is None:
            return float(DEFAULT_INTERVAL)
        token = raw.strip().split()[0] if raw.strip() else ""
        try:
            val = int(token)
        except ValueError:
            return float(DEFAULT_INTERVAL)
        if val in VALID_INTERVALS or val > 0:
            return float(max(1, min(60, val)))
        return float(DEFAULT_INTERVAL)

    def get_show_mode(self) -> bool:
        with self._lock:
            raw = self._data.get("ShowMode")
        if raw is None:
            return bool(DEFAULT_SHOW_MODE)
        return raw.strip().lower() in ("1", "true", "on", "yes")


def find_zapret_processes() -> list[int]:
    """Return PIDs of running winws2.exe / winws.exe processes via WinAPI."""
    snap = _kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if not snap or snap == INVALID_HANDLE_VALUE:
        return []
    pids: list[int] = []
    try:
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
        ok = _kernel32.Process32FirstW(snap, ctypes.byref(entry))
        while ok:
            if entry.szExeFile.lower() in TARGET_PROCESSES:
                pids.append(int(entry.th32ProcessID))
            ok = _kernel32.Process32NextW(snap, ctypes.byref(entry))
    finally:
        _kernel32.CloseHandle(snap)
    return pids


def query_zapret_service() -> tuple[int | None, int]:
    """Return (dwCurrentState, win32_error) for the zapret Windows service."""
    scm = _advapi32.OpenSCManagerW(None, None, SC_MANAGER_CONNECT)
    if not scm:
        return None, ctypes.get_last_error()
    try:
        svc = _advapi32.OpenServiceW(scm, SERVICE_NAME, SERVICE_QUERY_STATUS)
        if not svc:
            return None, ctypes.get_last_error()
        try:
            status = SERVICE_STATUS()
            if not _advapi32.QueryServiceStatus(svc, ctypes.byref(status)):
                return None, ctypes.get_last_error()
            return int(status.dwCurrentState), 0
        finally:
            _advapi32.CloseServiceHandle(svc)
    finally:
        _advapi32.CloseServiceHandle(scm)


def read_service_strategy() -> str | None:
    """Read installed service strategy name from HKLM without admin rights."""
    try:
        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE, SERVICE_REG_PATH, 0, winreg.KEY_QUERY_VALUE
        ) as key:
            val, _ = winreg.QueryValueEx(key, STRATEGY_REG_VALUE)
            if isinstance(val, str):
                cleaned = val.strip()
                return cleaned or None
    except OSError:
        return None
    return None


def read_bat_strategy(pids: list[int]) -> str | None:
    """Extract strategy name from console window title ('zapret: <name>')."""
    if not pids:
        return None
    pid_set = set(pids)
    found: list[str] = []

    def _callback(hwnd: int, _lparam: int) -> bool:
        proc_pid = wt.DWORD(0)
        _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(proc_pid))
        if proc_pid.value not in pid_set:
            return True
        length = _user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return True
        buf = ctypes.create_unicode_buffer(length + 1)
        if _user32.GetWindowTextW(hwnd, buf, length + 1) > 0:
            title = buf.value.strip()
            if title.lower().startswith("zapret:"):
                name = title.split(":", 1)[1].strip()
                if name:
                    found.append(name)
                    return False
        return True

    cb = WNDENUMPROC(_callback)
    _user32.EnumWindows(cb, 0)
    return found[0] if found else None


def stop_service_winapi(timeout_s: float = 5.0) -> tuple[bool, int]:
    """Stop zapret service directly via WinAPI. Returns (ok, win32_err)."""
    scm = _advapi32.OpenSCManagerW(None, None, SC_MANAGER_CONNECT)
    if not scm:
        return False, ctypes.get_last_error()
    try:
        svc = _advapi32.OpenServiceW(scm, SERVICE_NAME, SERVICE_STOP | SERVICE_QUERY_STATUS)
        if not svc:
            return False, ctypes.get_last_error()
        try:
            status = SERVICE_STATUS()
            if not _advapi32.ControlService(svc, SERVICE_CONTROL_STOP, ctypes.byref(status)):
                err = ctypes.get_last_error()
                if err != ERROR_SERVICE_NOT_ACTIVE:
                    return False, err
            deadline = time.monotonic() + timeout_s
            while time.monotonic() < deadline:
                if _advapi32.QueryServiceStatus(svc, ctypes.byref(status)):
                    if status.dwCurrentState == SERVICE_STOPPED:
                        return True, 0
                time.sleep(0.1)
            return True, 0
        finally:
            _advapi32.CloseServiceHandle(svc)
    finally:
        _advapi32.CloseServiceHandle(scm)


def start_service_winapi(timeout_s: float = 5.0) -> tuple[bool, int]:
    """Start zapret service directly via WinAPI. Returns (ok, win32_err)."""
    scm = _advapi32.OpenSCManagerW(None, None, SC_MANAGER_CONNECT)
    if not scm:
        return False, ctypes.get_last_error()
    try:
        svc = _advapi32.OpenServiceW(scm, SERVICE_NAME, SERVICE_START | SERVICE_QUERY_STATUS)
        if not svc:
            return False, ctypes.get_last_error()
        try:
            if not _advapi32.StartServiceW(svc, 0, None):
                err = ctypes.get_last_error()
                if err != ERROR_SERVICE_ALREADY_RUNNING:
                    return False, err
            status = SERVICE_STATUS()
            deadline = time.monotonic() + timeout_s
            while time.monotonic() < deadline:
                if _advapi32.QueryServiceStatus(svc, ctypes.byref(status)):
                    if status.dwCurrentState == SERVICE_RUNNING:
                        return True, 0
                time.sleep(0.1)
            return True, 0
        finally:
            _advapi32.CloseServiceHandle(svc)
    finally:
        _advapi32.CloseServiceHandle(scm)


def run_elevated(cmd_args: str, work_dir: str | None = None, wait_ms: int = 15000) -> bool:
    """Run cmd.exe hidden with UAC elevation via ShellExecuteExW."""
    sei = SHELLEXECUTEINFOW()
    sei.cbSize = ctypes.sizeof(SHELLEXECUTEINFOW)
    sei.fMask = SEE_MASK_NOCLOSEPROCESS
    sei.lpVerb = "runas"
    sei.lpFile = "cmd.exe"
    sei.lpParameters = cmd_args
    sei.lpDirectory = work_dir
    sei.nShow = SW_HIDE
    if not _shell32.ShellExecuteExW(ctypes.byref(sei)):
        err = ctypes.get_last_error()
        _log_err(f"ShellExecuteExW failed: err={err}")
        return False
    if sei.hProcess:
        try:
            _kernel32.WaitForSingleObject(sei.hProcess, wait_ms)
        finally:
            _kernel32.CloseHandle(sei.hProcess)
    return True


def _pick_default_bat(preferred_strategy: str | None) -> str | None:
    """Choose best .bat file in ZAPRET_DIR when service is not installed."""
    if not ZAPRET_DIR or not os.path.isdir(ZAPRET_DIR):
        return None
    candidates: list[str] = []
    if preferred_strategy:
        candidates.append(f"{preferred_strategy}.bat")
    candidates.extend(DEFAULT_BAT_CANDIDATES)
    for name in candidates:
        path = os.path.join(ZAPRET_DIR, name)
        if os.path.isfile(path):
            return path
    return None


class AddonRuntime:
    """Coordinates Zapret status polling, stdout JSON updates, settings, and click toggles."""

    def __init__(self, store: SettingsStore) -> None:
        self._store = store
        self._stdout_lock = threading.Lock()
        self._state_lock = threading.Lock()
        self._toggle_lock = threading.Lock()
        self._monitor_wake = threading.Event()

        self._toggling = False
        self._last_press = 0.0
        self._last_bat_strategy: str | None = None
        self._state: tuple[str, str, str] | None = None

    def _emit_json(self, obj: dict) -> None:
        line = json.dumps(obj, ensure_ascii=False)
        with self._stdout_lock:
            sys.stdout.write(line + "\n")
            sys.stdout.flush()

    def _emit_state(self, state: tuple[str, str, str]) -> None:
        text, icon, color = state
        # Omit 'label' intentionally so only lock icon + compact status appear on taskbar.
        self._emit_json({"text": text[:24], "icon": icon, "color": color})

    def _probe_visual_state(self, fallback_icon: str = ICON_LOCK_CLOSED) -> tuple[str, str, str]:
        """Return (display_text, icon_hex, hex_color_rgb)."""
        with self._toggle_lock:
            busy = self._toggling
        if busy:
            return "...", fallback_icon, COLOR_BUSY

        pids = find_zapret_processes()
        svc_state, svc_err = query_zapret_service()
        proc_running = len(pids) > 0
        svc_running = svc_state == SERVICE_RUNNING
        active = proc_running or svc_running

        if active and not svc_running:
            bat_name = read_bat_strategy(pids)
            if bat_name:
                self._last_bat_strategy = bat_name

        if not active:
            return "OFF", ICON_LOCK_CLOSED, COLOR_OFF

        if self._store.get_show_mode():
            if svc_running:
                mode_text = "SVC"
            elif svc_err != ERROR_ACCESS_DENIED or read_bat_strategy(pids) is not None:
                mode_text = "BAT"
            else:
                mode_text = "ON"
            return mode_text, ICON_LOCK_OPEN, COLOR_ON

        return "ON", ICON_LOCK_OPEN, COLOR_ON

    def refresh_and_notify(self, force: bool = False) -> None:
        with self._state_lock:
            prev_icon = self._state[1] if self._state is not None else ICON_LOCK_CLOSED
        new_state = self._probe_visual_state(fallback_icon=prev_icon)
        emit_state: tuple[str, str, str] | None = None
        with self._state_lock:
            if force or new_state != self._state:
                self._state = new_state
                emit_state = new_state
        if emit_state is not None:
            self._emit_state(emit_state)

    def handle_draw_fallback(self, rest: str) -> None:
        """Defensive fallback if draw is ever sent; never leave BatteryHub waiting."""
        key = ""
        try:
            parts = rest.split(" ", 1)
            key = parts[0].strip() if parts else ""
        except Exception as exc:
            _log_err(f"draw fallback parse error: {exc}")
        self._emit_json({"drawn": key or WIDGET_KEY})

    def trigger_toggle(self) -> None:
        now = time.monotonic()
        with self._toggle_lock:
            if self._toggling or (now - self._last_press) < 2.0:
                return
            self._toggling = True
            self._last_press = now

        self.refresh_and_notify()
        threading.Thread(target=self._run_toggle, daemon=True).start()

    def _run_toggle(self) -> None:
        try:
            pids = find_zapret_processes()
            svc_state, svc_err = query_zapret_service()
            active = len(pids) > 0 or svc_state == SERVICE_RUNNING

            if active:
                stopped_via_api = False
                if svc_state not in (None, SERVICE_STOPPED) and svc_err != ERROR_SERVICE_DOES_NOT_EXIST:
                    ok, _err = stop_service_winapi()
                    if ok and not find_zapret_processes():
                        stopped_via_api = True

                if not stopped_via_api:
                    run_elevated(
                        '/c net stop zapret >nul 2>&1 & taskkill /IM winws2.exe /IM winws.exe /F >nul 2>&1'
                    )
            else:
                if svc_err != ERROR_SERVICE_DOES_NOT_EXIST:
                    ok, err = start_service_winapi()
                    if not ok and err == ERROR_ACCESS_DENIED:
                        run_elevated('/c net start zapret >nul 2>&1')
                else:
                    preferred = self._last_bat_strategy or read_service_strategy()
                    bat_path = _pick_default_bat(preferred)
                    if bat_path:
                        run_elevated(
                            f'/c set "NO_UPDATE_CHECK=1" & call "{bat_path}"',
                            work_dir=ZAPRET_DIR,
                        )
                    else:
                        _log_err("zapret service not found and no .bat file available")
        except Exception as exc:
            _log_err(f"toggle failed: {exc}")
        finally:
            with self._toggle_lock:
                self._toggling = False
            self.refresh_and_notify()
            self._monitor_wake.set()

    def monitor_loop(self) -> None:
        while True:
            self._monitor_wake.clear()
            try:
                self.refresh_and_notify()
            except Exception as exc:
                _log_err(f"monitor check error: {exc}")
            self._monitor_wake.wait(timeout=self._store.get_interval())

    def _matches_widget(self, rest: str) -> bool:
        if not rest:
            return True
        token = rest.split(" ", 1)[0].strip()
        return token in ("", WIDGET_KEY, FOLDER_KEY)

    def run_stdin_loop(self) -> None:
        self.refresh_and_notify(force=True)
        threading.Thread(target=self.monitor_loop, daemon=True).start()

        while True:
            try:
                line = sys.stdin.readline()
            except Exception:
                break
            if line == "":
                break
            cmd = line.rstrip("\r\n")
            if not cmd:
                continue
            if cmd == "press" or cmd.startswith("press "):
                if self._matches_widget(cmd[6:] if len(cmd) > 5 else ""):
                    self.trigger_toggle()
            elif cmd == "click" or cmd.startswith("click "):
                if self._matches_widget(cmd[6:] if len(cmd) > 5 else ""):
                    self.trigger_toggle()
            elif cmd.startswith("draw "):
                self.handle_draw_fallback(cmd[5:])
            elif cmd.startswith("set "):
                rest = cmd[4:]
                if " " in rest:
                    key, value = rest.split(" ", 1)
                else:
                    key, value = rest, ""
                self._store.apply_set(key, value)
                if key == "Interval":
                    self._monitor_wake.set()
                elif key == "ShowMode":
                    self.refresh_and_notify()
            elif cmd.startswith("lang "):
                pass

        os._exit(0)


def main() -> None:
    _configure_stdio()
    store = SettingsStore(SETTINGS_PATH)
    runtime = AddonRuntime(store)
    runtime.run_stdin_loop()


if __name__ == "__main__":
    main()
