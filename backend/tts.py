import asyncio
import base64
import io
import re
import edge_tts
from backend.config import TONY_VOICE


def _clean_text_for_speech(text: str) -> str:
    """Removes markdown asterisks, hashes, and code blocks so TTS speaks cleanly."""
    clean = re.sub(r"```.*?```", "Code block displayed on screen.", text, flags=re.DOTALL)
    clean = re.sub(r"[*#`~>]", "", clean)
    clean = clean.replace("_", " ")
    clean = re.sub(r"\s+", " ", clean).strip()
    return clean


async def _synthesize_async(text: str) -> bytes:
    # Clean Communicate call without fragile pitch strings that can fail on edge-tts 7.x
    communicate = edge_tts.Communicate(text=text, voice=TONY_VOICE)
    audio_stream = io.BytesIO()
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            audio_stream.write(chunk["data"])
    return audio_stream.getvalue()


def generate_speech_base64(text: str) -> str:
    """Converts text to MP3 bytes via Edge Neural TTS and returns a base64 string."""
    clean_text = _clean_text_for_speech(text)
    if not clean_text:
        return ""
    try:
        loop = asyncio.new_event_loop()
        try:
            audio_bytes = loop.run_until_complete(_synthesize_async(clean_text))
        finally:
            loop.close()
        if audio_bytes:
            return base64.b64encode(audio_bytes).decode("utf-8")
    except Exception as e:
        print(f"[Edge-TTS Warning]: {e}")
    return ""
