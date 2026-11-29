import json
import os
import re
import subprocess
import webbrowser
from pathlib import Path
import psutil
try:
    from ddgs import DDGS
except ImportError:  # older installs
    from duckduckgo_search import DDGS
from backend.telemetry import get_live_telemetry, fetch_latest_emails

WINDOWS_APP_MAP = {
    "clock": "ms-clock:",
    "alarm": "ms-clock:",
    "alarms": "ms-clock:",
    "timer": "ms-clock:",
    "stopwatch": "ms-clock:",
    "movies": "mswindowsvideo:",
    "movies & tv": "mswindowsvideo:",
    "films & tv": "mswindowsvideo:",
    "video player": "mswindowsvideo:",
    "media player": "mswindowsvideo:",
    "music": "mswindowsmusic:",
    "photos": "ms-photos:",
    "gallery": "ms-photos:",
    "camera": "microsoft.windows.camera:",
    "calendar": "outlookcal:",
    "mail": "outlookmail:",
    "email": "outlookmail:",
    "emails": "outlookmail:",
    "outlook": "outlookmail:",
    "weather": "msnweather:",
    "store": "ms-windows-store:",
    "microsoft store": "ms-windows-store:",
    "settings": "ms-settings:",
    "wifi": "ms-settings:network-wifi",
    "bluetooth": "ms-settings:bluetooth",
    "display": "ms-settings:display",
    "sound": "ms-settings:sound",
    "calculator": "calc",
    "calc": "calc",
    "notepad": "notepad",
    "paint": "mspaint",
    "cmd": "cmd",
    "command prompt": "cmd",
    "powershell": "powershell",
    "terminal": "wt",
    "task manager": "taskmgr",
    "control panel": "control",
    "snipping tool": "ms-screenclip:",
    "vscode": "code",
    "vs code": "code",
    "visual studio code": "code",
    "chrome": "chrome",
    "google chrome": "chrome",
    "edge": "msedge",
    "microsoft edge": "msedge",
    "brave": "brave",
    "firefox": "firefox",
    "explorer": "explorer",
    "file explorer": "explorer",
    "files": "explorer",
    "this pc": "explorer",
    "my computer": "explorer",
    "spotify": "spotify:",
    "whatsapp": "whatsapp:",
    "word": "winword",
    "excel": "excel",
    "powerpoint": "powerpnt",
}

PROCESS_MAP = {
    "vscode": "Code.exe",
    "vs code": "Code.exe",
    "chrome": "chrome.exe",
    "google chrome": "chrome.exe",
    "edge": "msedge.exe",
    "notepad": "notepad.exe",
    "calculator": "CalculatorApp.exe",
    "clock": "Time.exe",
    "movies": "Video.UI.exe",
    "spotify": "Spotify.exe",
    "whatsapp": "WhatsApp.exe",
    "cmd": "cmd.exe",
    "explorer": "explorer.exe",
}

# Never terminate these, even if asked (substring/typo matches used to be able to hit them)
PROTECTED_PROCESSES = {
    "system", "registry", "smss.exe", "csrss.exe", "wininit.exe", "winlogon.exe",
    "services.exe", "lsass.exe", "svchost.exe", "dwm.exe", "fontdrvhost.exe",
    "python.exe", "pythonw.exe",  # T.O.N.Y. itself
}

_SHELL_UNSAFE = set('"&|<>^%\r\n`')


def _launch(target: str) -> bool:
    """Launches an app/URI via the Windows shell. Rejects characters that could inject commands."""
    if not target or any(ch in _SHELL_UNSAFE for ch in target):
        return False
    subprocess.Popen(f'start "" "{target}"', shell=True)
    return True


_START_APPS_CACHE = None


def _get_installed_start_apps() -> dict:
    global _START_APPS_CACHE
    if _START_APPS_CACHE is not None:
        return _START_APPS_CACHE

    apps = {}
    try:
        startupinfo = None
        if hasattr(subprocess, "STARTUPINFO"):
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW

        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", "Get-StartApps | ConvertTo-Json"],
            capture_output=True,
            text=True,
            timeout=4.0,
            startupinfo=startupinfo,
        )
        if res.returncode == 0 and res.stdout.strip():
            data = json.loads(res.stdout)
            if isinstance(data, dict):
                data = [data]
            for item in data:
                name = str(item.get("Name", "")).strip().lower()
                appid = str(item.get("AppID", "")).strip()
                if name and appid:
                    apps[name] = appid
    except Exception:
        pass

    _START_APPS_CACHE = apps
    return apps


def read_unread_emails() -> str:
    """Reads the user's latest or unread emails aloud and summarizes the inbox."""
    emails = fetch_latest_emails()
    if not emails:
        return "Your inbox is completely clear, Sir."
    top = emails[:3]
    summary = "; ".join([f"From {e['sender']} regarding {e['subject']}" for e in top])
    return f"You have {len(emails)} recent emails in your inbox, Sir. Top messages: {summary}."


def open_email_client(provider: str = "gmail") -> str:
    """Opens the user's email inbox (Gmail or Windows Outlook Mail).

    Args:
        provider: Either 'gmail' or 'outlook'.
    """
    if "outlook" in provider.lower():
        subprocess.Popen('start "" "outlookmail:"', shell=True)
        return "Opened Windows Mail and Outlook, Sir."
    webbrowser.open("https://mail.google.com")
    return "Opened your Gmail inbox in the browser, Sir."


def open_folder(folder_name: str = "") -> str:
    """Opens a local folder on the Windows laptop (e.g. 'downloads', 'documents', 'desktop', 'videos', 'pictures', 'music', or any folder name).

    Args:
        folder_name: Name or path of the folder to open.
    """
    home = Path.home()
    clean = folder_name.strip().lower()
    for word in ["open", "folder", "directory", "my", "the", "please"]:
        clean = re.sub(rf"\b{word}\b", "", clean).strip()

    known_folders = {
        "": home,
        "home": home,
        "user": home,
        "downloads": home / "Downloads",
        "download": home / "Downloads",
        "documents": home / "Documents",
        "document": home / "Documents",
        "docs": home / "Documents",
        "desktop": home / "Desktop",
        "pictures": home / "Pictures",
        "photos": home / "Pictures",
        "videos": home / "Videos",
        "movies": home / "Videos",
        "music": home / "Music",
        "c": Path("C:/"),
        "c drive": Path("C:/"),
        "d": Path("D:/"),
        "d drive": Path("D:/"),
    }

    if not clean or clean in ["explorer", "file", "files", "this pc", "computer"]:
        subprocess.Popen("explorer.exe", shell=True)
        return "Opened File Explorer, Sir."

    if clean in known_folders:
        target_path = known_folders[clean]
        if target_path.exists():
            os.startfile(str(target_path))
            return f"Opened {clean.title()} folder, Sir."

    direct = Path(folder_name.strip())
    if direct.exists():
        os.startfile(str(direct))
        return f"Opened {direct}, Sir."

    search_roots = [home / "Desktop", home / "Documents", home / "Downloads", home]
    for root in search_roots:
        if not root.exists():
            continue
        try:
            for item in root.iterdir():
                if item.is_dir() and clean in item.name.lower():
                    os.startfile(str(item))
                    return f"Opened folder {item.name}, Sir."
        except Exception:
            continue

    subprocess.Popen("explorer.exe", shell=True)
    return f"Opened File Explorer to locate {folder_name}, Sir."


def play_movies_or_media(movie_name: str = "") -> str:
    """Plays movies or video files from the laptop, or opens the Windows Movies & TV player.

    Args:
        movie_name: Optional specific movie/video title to search and play.
    """
    home = Path.home()
    video_dirs = [
        home / "Videos",
        home / "Downloads",
        home / "Desktop",
        Path("D:/Movies"),
        Path("D:/Videos"),
        Path("E:/Movies"),
    ]
    video_exts = {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".webm"}

    clean_query = movie_name.strip().lower()
    for ignore in ["play", "movie", "movies", "video", "videos", "open", "watch"]:
        clean_query = re.sub(rf"\b{ignore}\b", "", clean_query).strip()

    found_videos = []
    for vdir in video_dirs:
        if not vdir.exists():
            continue
        try:
            for root, dirs, files in os.walk(vdir):
                dirs[:] = [d for d in dirs if not d.startswith(".") and d != "node_modules"]
                if len(Path(root).relative_to(vdir).parts) >= 4:
                    dirs[:] = []
                for f in files:
                    ext = Path(f).suffix.lower()
                    if ext in video_exts:
                        full_path = Path(root) / f
                        if clean_query and clean_query in f.lower():
                            os.startfile(str(full_path))
                            return f"Now playing {f}, Sir."
                        found_videos.append(full_path)
        except Exception:
            continue

    if found_videos and not clean_query:
        latest_video = max(found_videos, key=lambda p: p.stat().st_mtime)
        os.startfile(str(latest_video))
        return f"Playing {latest_video.name}, Sir."

    try:
        subprocess.Popen('start "" "mswindowsvideo:"', shell=True)
        if clean_query:
            return f"I couldn't find a video matching {clean_query}, Sir. I've opened the Movies and TV player instead."
        return "Launched the Movies & TV player, Sir."
    except Exception:
        if (home / "Videos").exists():
            os.startfile(str(home / "Videos"))
        return "Opened your Videos library, Sir."


def open_application(app_name: str) -> str:
    """Opens any installed application, system tool, folder, media player, email, or website on the Windows laptop.

    Args:
        app_name: Name of the app to open (e.g., 'clock', 'chrome', 'movies', 'folder', 'gmail', 'vscode', 'calculator', 'whatsapp', 'spotify').
    """
    raw = app_name.strip()
    clean = raw.lower()
    for prefix in ["open", "launch", "start", "run", "play", "the", "app", "application", "my"]:
        clean = re.sub(rf"^{prefix}\s+", "", clean).strip()

    if "folder" in raw.lower() or clean in ["downloads", "documents", "desktop", "pictures", "videos", "explorer", "file explorer"]:
        return open_folder(clean)

    if clean in ["movie", "movies", "video", "videos", "film", "films"] or "play movie" in raw.lower():
        return play_movies_or_media(clean)

    if clean in ["gmail", "inbox"]:
        return open_email_client("gmail")

    if clean.startswith("http://") or clean.startswith("https://"):
        webbrowser.open(clean)
        return f"Opened {clean} in your browser, Sir."

    web_shortcuts = {
        "youtube": "https://www.youtube.com",
        "github": "https://github.com",
        "google": "https://www.google.com",
        "netflix": "https://www.netflix.com",
    }
    if clean in web_shortcuts:
        webbrowser.open(web_shortcuts[clean])
        return f"Opened {clean.title()} in your browser, Sir."

    if clean in WINDOWS_APP_MAP:
        _launch(WINDOWS_APP_MAP[clean])
        return f"Opened {clean.title()}, Sir."

    installed_apps = _get_installed_start_apps()
    matched_appid = installed_apps.get(clean)
    matched_name = clean
    if not matched_appid and len(clean) >= 3:
        for name, appid in installed_apps.items():
            if clean in name or (len(name) >= 3 and name in clean):
                matched_appid = appid
                matched_name = name
                break

    if matched_appid and not any(ch in _SHELL_UNSAFE for ch in matched_appid):
        subprocess.Popen(f'explorer.exe "shell:AppsFolder\\{matched_appid}"', shell=True)
        return f"Opened {matched_name.title()}, Sir."

    try:
        if _launch(clean):
            return f"Launched {raw}, Sir."
        return f"I couldn't safely open {raw}, Sir."
    except Exception as e:
        return f"Unable to open {raw}: {str(e)}"


def close_application(app_name: str) -> str:
    """Closes or terminates a running application on the Windows laptop.

    Args:
        app_name: Name of the application to close (e.g., 'chrome', 'notepad', 'clock', 'vscode').
    """
    clean = app_name.strip().lower()
    if not clean:
        return "Please tell me which application to close, Sir."
    target_proc = PROCESS_MAP.get(clean, clean if clean.endswith(".exe") else f"{clean}.exe").lower()
    if target_proc in PROTECTED_PROCESSES:
        return f"{app_name} is a protected system process, Sir. I won't terminate it."

    killed = []
    for proc in psutil.process_iter(["name"]):
        try:
            p_name = proc.info["name"]
            # Exact process-name match only: the old substring match could kill unrelated apps
            if p_name and p_name.lower() == target_proc:
                proc.terminate()
                killed.append(p_name)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    if killed:
        return f"Terminated {', '.join(set(killed))}, Sir."
    return f"No active process found matching {app_name}, Sir."


def system_power_control(action: str) -> str:
    """Controls laptop power state in the background when commanded: shutdown, restart, cancel_shutdown, or lock.

    Args:
        action: One of 'shutdown', 'restart', 'cancel_shutdown', or 'lock'.
    """
    act = action.strip().lower()
    if act == "shutdown":
        os.system("shutdown /s /t 10")
        return "System shutdown initiated in 10 seconds, Sir. Say cancel shutdown to abort."
    elif act == "restart":
        os.system("shutdown /r /t 10")
        return "System restart initiated in 10 seconds, Sir."
    elif act == "cancel_shutdown":
        os.system("shutdown /a")
        return "Scheduled system shutdown aborted, Sir."
    elif act == "lock":
        os.system("rundll32.exe user32.dll,LockWorkStation")
        return "Workstation locked, Sir."
    return f"Unrecognized power command: {action}"


def get_system_status() -> str:
    """Returns real-time CPU usage, available RAM, GPU load, disk space, and battery status."""
    t = get_live_telemetry()
    return (
        f"CPU is at {t['cpu_percent']}%, Memory is at {t['ram_percent']}% with "
        f"{t['ram_available_gb']} GB available, GPU is at {t['gpu_percent']}%, "
        f"and Storage is at {t['disk_percent']}%."
    )


def search_internet(query: str) -> str:
    """Searches the live internet for real-time news, facts, weather, or answers.

    Args:
        query: Search query string.
    """
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=4))
        if not results:
            return "No live web results found."
        return "\n\n".join([f"{r.get('title')}: {r.get('body')}" for r in results])
    except Exception as e:
        return f"Web search error: {str(e)}"
