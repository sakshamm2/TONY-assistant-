import copy
import json
import os
import threading
from datetime import datetime
from backend.config import DATA_DIR

MEMORY_FILE = DATA_DIR / "memory.json"
TASKS_FILE = DATA_DIR / "tasks.json"
EMAILS_FILE = DATA_DIR / "emails.json"

_lock = threading.RLock()

DEFAULT_TASKS = [
    {"id": 1, "title": "Finalize project proposal", "due": "Today", "done": True},
    {"id": 2, "title": "Review design concepts", "due": "Today", "done": True},
    {"id": 3, "title": "Prepare quarterly report", "due": "Tomorrow", "done": False},
    {"id": 4, "title": "Plan team offsite", "due": "Nov 18", "done": False},
    {"id": 5, "title": "Research AI integrations", "due": "Nov 20", "done": False},
    {"id": 6, "title": "Update personal goals", "due": "Nov 22", "done": False},
]

DEFAULT_EMAILS = [
    {
        "sender": "Product Team",
        "subject": "Q4 Roadmap & Architecture Update",
        "time": "10:24",
        "unread": True,
        "snippet": "Please review the updated neural HUD milestones before Monday's sync."
    },
    {
        "sender": "Alex Chen",
        "subject": "Design Review Feedback",
        "time": "09:17",
        "unread": True,
        "snippet": "The glassmorphic interface and center sphere layout look super clean."
    },
    {
        "sender": "Operations",
        "subject": "Weekly Tower Logistics Summary",
        "time": "08:03",
        "unread": True,
        "snippet": "Floor-wise inventory and automated Excel tracking sheets have been synced."
    },
    {
        "sender": "GitHub",
        "subject": "[sakshamm2/TONY-AI] Build & Push Notification",
        "time": "Yesterday",
        "unread": False,
        "snippet": "Repository main branch updated successfully with zero warnings."
    },
    {
        "sender": "System Security",
        "subject": "Workstation Diagnostics Complete",
        "time": "Yesterday",
        "unread": False,
        "snippet": "All local ports, firewall rules, and neural API keys are verified."
    },
]


def _load_json(path, default):
    with _lock:
        if not path.exists():
            _save_json(path, default)
            return copy.deepcopy(default)
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            # Keep the unreadable file as a backup instead of silently overwriting it later
            try:
                os.replace(path, path.with_suffix(path.suffix + ".bak"))
            except OSError:
                pass
            return copy.deepcopy(default)


def _save_json(path, data):
    """Atomic write so a crash mid-save can never leave a half-written/corrupt file."""
    with _lock:
        tmp = path.with_suffix(path.suffix + ".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        os.replace(tmp, path)


def save_to_memory(fact: str) -> str:
    """Saves an important personal fact, preference, or note about the user to permanent memory.

    Args:
        fact: The statement or fact to remember across sessions.
    """
    with _lock:
        memories = _load_json(MEMORY_FILE, [])
        memories.append({
            "fact": fact,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M")
        })
        _save_json(MEMORY_FILE, memories)
    return f"Stored in permanent memory: {fact}"


def get_all_memories() -> list:
    return _load_json(MEMORY_FILE, [])


def get_all_memories_text() -> str:
    memories = get_all_memories()
    if not memories:
        return "No prior memories stored yet."
    # Only the most recent entries go into the prompt so it can't grow without limit
    recent = memories[-50:]
    return "\n".join([f"- {m.get('fact', '')} ({m.get('timestamp', '')})" for m in recent])


def get_tasks() -> list:
    return _load_json(TASKS_FILE, DEFAULT_TASKS)


def add_user_task(title: str, due: str = "Today") -> str:
    """Adds a new task to the user's HUD Tasks list.

    Args:
        title: Task description.
        due: Due date label (e.g. 'Today', 'Tomorrow').
    """
    with _lock:
        tasks = get_tasks()
        new_id = max([t.get("id", 0) for t in tasks], default=0) + 1
        tasks.insert(0, {"id": new_id, "title": title, "due": due, "done": False})
        _save_json(TASKS_FILE, tasks)
    return f"Added task '{title}' for {due}, Sir."


def toggle_task_status(task_id: int) -> list:
    with _lock:
        tasks = get_tasks()
        for t in tasks:
            if t.get("id") == task_id:
                t["done"] = not t.get("done", False)
                break
        _save_json(TASKS_FILE, tasks)
        return tasks


def get_cached_emails() -> list:
    return _load_json(EMAILS_FILE, DEFAULT_EMAILS)
