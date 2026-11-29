# T.O.N.Y. v4.0 - Holographic HUD & Live Calendar Sync

T.O.N.Y. (Tactical Operational Neural System) is a fullscreen Mark 85 holographic desktop voice AI assistant for Windows, built with Python, Flask, the Google GenAI SDK, and a responsive glassmorphic HTML5 interface.

## What's New in v4.0

- **Holographic 3D Particle Sphere HUD**: A fully redesigned center column featuring a rotating cyan-and-gold segmented particle sphere with a bottom rim lens flare and a subtle 3D wireframe planetary horizon grid.
- **Symmetrical Microphone Waveform Pill**: The voice UI has been collapsed into a sleek, pill-shaped horizontal waveform bar with the recording orb directly in the center and a clean "Type a command" bar just below it.
- **Bulletproof Direct Audio Engine (Browser Fallback)**: Bypasses the Chromium WebAudio context suspended state bug by rendering edge-TTS audio bytes directly into a raw HTML5 `<audio>` element with `volume=1.0`. Also features an automatic Microsoft Edge local synthesis fallback and a "🔊 AUDIO ON" test button.
- **Live Google Calendar Connection (`.ics` Feed)**: The left Calendar card now seamlessly syncs with your live Google Calendar. By pasting your secret `.ics` address into `.env`, T.O.N.Y. dynamically populates the Schedule list and reads out your upcoming events.
- **Silent Windows Startup Registration**: Includes `scripts/register_startup.py` which automatically drops a stealthy `.vbs` wrapper into your `shell:startup` folder and Windows Registry, allowing T.O.N.Y. to launch silently in the background when you turn on your PC without flashing a CMD window.

## Quick Start

1. Extract the ZIP and open the `TONY-AI-Assistant` folder in VS Code.
2. Rename `.env.example` to `.env` and add your `GEMINI_API_KEY` and `GOOGLE_CALENDAR_ICS_URL`.
3. Run:
   ```powershell
   python -m venv venv
   .\venv\Scripts\activate
   pip install -r requirements.txt
   python main.py
   ```
4. (Optional) Run `python scripts/register_startup.py` to make T.O.N.Y. open silently every time Windows boots.
