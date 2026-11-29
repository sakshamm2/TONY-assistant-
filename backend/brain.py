import re
from datetime import datetime
from google import genai
from google.genai import types
from backend.config import GEMINI_API_KEY, SYSTEM_INSTRUCTION
from backend.memory import save_to_memory, get_all_memories_text, add_user_task
from backend.system_tools import (
    open_application,
    open_folder,
    play_movies_or_media,
    close_application,
    system_power_control,
    get_system_status,
    search_internet,
    read_unread_emails,
    open_email_client,
)


class TonyBrain:
    def __init__(self):
        self.client = (
            genai.Client(
                api_key=GEMINI_API_KEY,
                http_options={"api_version": "v1beta"},
            )
            if GEMINI_API_KEY
            else None
        )
        self.history = []
        self.tools = [
            open_application,
            open_folder,
            play_movies_or_media,
            close_application,
            system_power_control,
            get_system_status,
            search_internet,
            save_to_memory,
            add_user_task,
            read_unread_emails,
            open_email_client,
        ]

    def _build_system_prompt(self) -> str:
        now = datetime.now().strftime("%A, %B %d, %Y at %I:%M %p")
        memories = get_all_memories_text()
        return (
            f"{SYSTEM_INSTRUCTION}\n\n"
            f"Current Local PC Time: {now}\n"
            f"Known User Memories:\n{memories}"
        )

    def _fast_local_command(self, text: str):
        clean = text.strip().lower()

        # Email shortcuts
        if clean in ["read emails", "read my emails", "check emails", "check my emails", "unread emails"]:
            return read_unread_emails()
        if clean in ["open mail", "open email", "open emails", "open gmail"]:
            return open_email_client("gmail")

        # Background Power commands
        if clean in ["shutdown", "shut down", "shut down pc", "shutdown laptop", "pc band karo"]:
            return system_power_control("shutdown")
        if clean in ["cancel shutdown", "abort shutdown", "stop shutdown"]:
            return system_power_control("cancel_shutdown")
        if clean in ["lock pc", "lock screen", "lock laptop", "lock workstation"]:
            return system_power_control("lock")
        if clean in ["system status", "system scan", "check system", "diagnostics"]:
            return get_system_status()

        # Open folder shortcuts (before the movie shortcut so 'open videos' opens the folder)
        if re.match(r"^open\s+(?:my\s+)?(?:videos?|pictures?|music)\s*(?:folder)?$", clean):
            return open_folder(re.sub(r"^open\s+(?:my\s+)?|\s*folder$", "", clean))

        # Play movies / videos
        m_media = re.match(r"^(play|open|watch)\s+(?:movies?|videos?|films?)\s*(.*)$", clean)
        if m_media:
            return play_movies_or_media(m_media.group(2).strip())

        # Open folder
        if "open folder" in clean or re.match(r"^open\s+(downloads?|documents?|desktop|pictures?|videos?|music)\s*(?:folder)?$", clean):
            target = re.sub(r"\b(open|folder|my|the)\b", "", clean).strip()
            return open_folder(target)

        # Open <app>
        m_open = re.match(r"^(?:please\s+)?(?:open|launch|start|run)\s+(.+)$", clean)
        if m_open:
            return open_application(m_open.group(1).strip())

        m_hindi_open = re.match(r"^(.+?)\s+(?:kholo|khol\s+do|chalu\s+karo|open\s+karo)$", clean)
        if m_hindi_open:
            return open_application(m_hindi_open.group(1).strip())

        # Close <app>
        m_close = re.match(r"^(?:please\s+)?(?:close|kill|exit|quit|stop)\s+(.+)$", clean)
        if m_close:
            return close_application(m_close.group(1).strip())

        m_hindi_close = re.match(r"^(.+?)\s+(?:band\s+karo|band\s+kar\s+do|close\s+karo)$", clean)
        if m_hindi_close:
            return close_application(m_hindi_close.group(1).strip())

        return None

    def process_message(self, user_text: str) -> str:
        fast_result = self._fast_local_command(user_text)
        if fast_result:
            return fast_result

        if not self.client:
            return "Sir, please add your Gemini API key in the .env file. Local app and email commands are ready."

        self.history.append(
            types.Content(role="user", parts=[types.Part.from_text(text=user_text)])
        )
        history_len_before = len(self.history) - 1

        try:
            response = self.client.models.generate_content(
                model="gemini-2.5-flash",
                contents=self.history,
                config=types.GenerateContentConfig(
                    system_instruction=self._build_system_prompt(),
                    tools=self.tools,
                    temperature=0.7,
                ),
            )
            reply = response.text or "Task completed, Sir."
            self.history.append(
                types.Content(role="model", parts=[types.Part.from_text(text=reply)])
            )
            if len(self.history) > 20:
                self.history = self.history[-20:]
                # Gemini expects the conversation to begin with a user turn
                while self.history and self.history[0].role != "user":
                    self.history.pop(0)
            return reply
        except Exception as e:
            print(f"[Gemini Error]: {e}")
            # Drop the unanswered user turn so we never send two user turns in a row
            del self.history[history_len_before:]
            try:
                fallback = self.client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=user_text,
                    config=types.GenerateContentConfig(
                        system_instruction=self._build_system_prompt(),
                    ),
                )
                return fallback.text or "Task completed, Sir."
            except Exception as inner_e:
                print(f"[Gemini Fallback Error]: {inner_e}")
                return "Sir, I'm having trouble reaching the Gemini service. Please check your API key and internet connection."


def get_time_greeting() -> str:
    hour = datetime.now().hour
    if 5 <= hour < 12:
        period = "Good morning"
    elif 12 <= hour < 17:
        period = "Good afternoon"
    else:
        period = "Good evening"
    return f"{period}, Sir. All systems are online and your audio channel is active. How can I help you today?"
