import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
VENV_PYTHONW = PROJECT_ROOT / "venv" / "Scripts" / "pythonw.exe"
SYS_PYTHONW = Path(sys.executable).with_name("pythonw.exe")
PYTHONW_EXE = VENV_PYTHONW if VENV_PYTHONW.exists() else SYS_PYTHONW
MAIN_SCRIPT = PROJECT_ROOT / "main.py"

STARTUP_FOLDER = (
    Path(os.environ["APPDATA"])
    / "Microsoft"
    / "Windows"
    / "Start Menu"
    / "Programs"
    / "Startup"
)
VBS_PATH = STARTUP_FOLDER / "TONY_Assistant_Autostart.vbs"
LOCAL_VBS = PROJECT_ROOT / "scripts" / "launch_tony_silent.vbs"


def enable_autostart() -> str:
    """Registers T.O.N.Y. as a silent, maximized default startup app when Windows boots."""
    vbs_content = (
        'Set WshShell = CreateObject("WScript.Shell")\n'
        f'WshShell.CurrentDirectory = "{PROJECT_ROOT}"\n'
        f'WshShell.Run """{PYTHONW_EXE}"" ""{MAIN_SCRIPT}""", 0, False\n'
    )

    LOCAL_VBS.parent.mkdir(exist_ok=True)
    with open(LOCAL_VBS, "w", encoding="utf-8") as f:
        f.write(vbs_content)

    STARTUP_FOLDER.mkdir(parents=True, exist_ok=True)
    with open(VBS_PATH, "w", encoding="utf-8") as f:
        f.write(vbs_content)

    try:
        import winreg
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0,
            winreg.KEY_SET_VALUE,
        )
        winreg.SetValueEx(key, "TONY_AI_Assistant", 0, winreg.REG_SZ, f'wscript.exe "{LOCAL_VBS}"')
        winreg.CloseKey(key)
    except Exception as e:
        print(f"[Registry Notice]: {e}")

    msg = f"T.O.N.Y. is now registered to launch automatically on Windows startup:\n- Startup Folder: {VBS_PATH}\n- Registry Key: HKCU\\...\\Run\\TONY_AI_Assistant"
    print(msg)
    return msg


if __name__ == "__main__":
    enable_autostart()
