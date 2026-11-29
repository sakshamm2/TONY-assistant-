import imaplib
import email
from datetime import datetime
from email.header import decode_header, make_header
from email.utils import parsedate_to_datetime
import subprocess
import threading
import time
import psutil
from backend.config import EMAIL_ADDRESS, EMAIL_APP_PASSWORD
from backend.memory import get_cached_emails

_telemetry_cache = {
    "cpu_percent": 12.0,
    "ram_percent": 48.0,
    "ram_available_gb": 8.0,
    "ram_used_gb": 7.5,
    "ram_total_gb": 16.0,
    "gpu_percent": 6.0,
    "disk_percent": 51.0,
    "disk_free_gb": 120.0,
    "net_mbps": 1.2,
    "battery_percent": 100,
    "power_plugged": True,
    "uptime_str": "2h 15m",
    "health_score": 96,
}

_live_emails_cache = None
_email_lock = threading.Lock()
EMAIL_REFRESH_SECONDS = 60
EMAIL_RETRY_SECONDS = 300


def _decode(value) -> str:
    try:
        return str(make_header(decode_header(value or "")))
    except Exception:
        return str(value or "")


def _fetch_emails_imap() -> list:
    """One IMAP round-trip. Uses read-only mode and BODY.PEEK so it never marks mail as read."""
    mail = imaplib.IMAP4_SSL("imap.gmail.com", 993, timeout=10)
    try:
        mail.login(EMAIL_ADDRESS, EMAIL_APP_PASSWORD)
        mail.select("INBOX", readonly=True)
        _, search_data = mail.search(None, "ALL")
        mail_ids = search_data[0].split()
        results = []
        for m_id in mail_ids[-5:][::-1]:
            _, msg_data = mail.fetch(m_id, "(FLAGS BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])")
            for part in msg_data:
                if not isinstance(part, tuple):
                    continue
                unread = b"\\Seen" not in part[0]
                msg = email.message_from_bytes(part[1])
                subject = _decode(msg.get("Subject")) or "No Subject"
                sender_raw = _decode(msg.get("From")) or "Unknown"
                sender = sender_raw.split("<")[0].strip().strip('"') or sender_raw
                time_label = "Recent"
                try:
                    dt = parsedate_to_datetime(msg.get("Date"))
                    local = dt.astimezone()
                    time_label = (
                        local.strftime("%H:%M")
                        if local.date() == datetime.now().date()
                        else local.strftime("%b %d")
                    )
                except Exception:
                    pass
                results.append({
                    "sender": sender[:24],
                    "subject": subject[:48],
                    "time": time_label,
                    "unread": unread,
                    "snippet": subject,
                })
        return results
    finally:
        try:
            mail.logout()
        except Exception:
            pass


def _email_worker():
    """Refreshes the inbox in the background so HTTP requests never block on IMAP."""
    global _live_emails_cache
    while True:
        delay = EMAIL_REFRESH_SECONDS
        try:
            results = _fetch_emails_imap()
            with _email_lock:
                _live_emails_cache = results
        except Exception as e:
            print(f"[Email Warning]: {e}")
            delay = EMAIL_RETRY_SECONDS  # back off so a bad password doesn't hammer Gmail
        time.sleep(delay)


def fetch_latest_emails() -> list:
    """Returns live Gmail messages if configured and loaded, else the demo HUD inbox."""
    if EMAIL_ADDRESS and EMAIL_APP_PASSWORD:
        with _email_lock:
            if _live_emails_cache is not None:
                return list(_live_emails_cache)
    return get_cached_emails()


def _query_gpu_usage() -> float:
    startupinfo = None
    if hasattr(subprocess, "STARTUPINFO"):
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW

    try:
        res = subprocess.run(
            ["nvidia-smi", "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=1.2,
            startupinfo=startupinfo,
        )
        if res.returncode == 0 and res.stdout.strip():
            val = res.stdout.strip().splitlines()[0].strip()
            return round(float(val), 1)
    except Exception:
        pass

    try:
        ps_cmd = (
            r'try { '
            r'$c = (Get-Counter "\GPU Engine(*engtype_3D)\Utilization Percentage" -ErrorAction Stop).CounterSamples | '
            r'Measure-Object -Property CookedValue -Sum; '
            r'[math]::Round([math]::Min($c.Sum, 100), 1) '
            r'} catch { 0 }'
        )
        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_cmd],
            capture_output=True,
            text=True,
            timeout=2.0,
            startupinfo=startupinfo,
        )
        if res.returncode == 0 and res.stdout.strip():
            return float(res.stdout.strip().splitlines()[-1])
    except Exception:
        pass
    return 0.0


def _format_uptime(boot_time: float) -> str:
    elapsed = int(time.time() - boot_time)
    days, rem = divmod(elapsed, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, _ = divmod(rem, 60)
    if days > 0:
        return f"{days}d {hours}h"
    return f"{hours}h {minutes}m"


def _telemetry_worker():
    prev_net = psutil.net_io_counters()
    prev_time = time.time()
    tick = 0

    while True:
        try:
            cpu = psutil.cpu_percent(interval=0.8)
            mem = psutil.virtual_memory()
            ram_pct = round(mem.percent, 1)
            ram_avail = round(mem.available / (1024 ** 3), 1)
            ram_used = round(mem.used / (1024 ** 3), 1)
            ram_total = round(mem.total / (1024 ** 3), 1)

            try:
                disk = psutil.disk_usage("C:\\")
            except Exception:
                disk = psutil.disk_usage("/")
            disk_pct = round(disk.percent, 1)
            disk_free = round(disk.free / (1024 ** 3), 1)

            now = time.time()
            cur_net = psutil.net_io_counters()
            dt = max(now - prev_time, 0.1)
            bytes_sec = ((cur_net.bytes_sent - prev_net.bytes_sent) +
                         (cur_net.bytes_recv - prev_net.bytes_recv)) / dt
            net_mbps = round((bytes_sec * 8) / 1_000_000, 2)
            prev_net = cur_net
            prev_time = now

            bat = psutil.sensors_battery()
            if bat:
                bat_pct = int(bat.percent)
                plugged = bool(bat.power_plugged)
            else:
                bat_pct = 100
                plugged = True

            gpu_pct = _telemetry_cache["gpu_percent"]
            if tick % 3 == 0:
                gpu_pct = _query_gpu_usage()
            tick += 1

            uptime_str = _format_uptime(psutil.boot_time())
            avg_stress = (cpu * 0.4) + (ram_pct * 0.4) + (disk_pct * 0.2)
            health = int(max(65, min(99, 100 - (avg_stress * 0.2))))

            _telemetry_cache.update({
                "cpu_percent": cpu,
                "ram_percent": ram_pct,
                "ram_available_gb": ram_avail,
                "ram_used_gb": ram_used,
                "ram_total_gb": ram_total,
                "gpu_percent": gpu_pct,
                "disk_percent": disk_pct,
                "disk_free_gb": disk_free,
                "net_mbps": net_mbps,
                "battery_percent": bat_pct,
                "power_plugged": plugged,
                "uptime_str": uptime_str,
                "health_score": health,
            })
        except Exception:
            pass
        time.sleep(1.0)


def start_telemetry_monitor():
    threading.Thread(target=_telemetry_worker, daemon=True).start()
    if EMAIL_ADDRESS and EMAIL_APP_PASSWORD:
        threading.Thread(target=_email_worker, daemon=True).start()


def get_live_telemetry() -> dict:
    return dict(_telemetry_cache)
