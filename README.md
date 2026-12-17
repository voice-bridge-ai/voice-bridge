# voice-bridge

Real-time bidirectional voice-to-voice translation for calls across desktop and mobile.

## Local Setup

1. Create and activate a virtual environment:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```

3. Copy `.env.example` to `.env` and add your API key (`GROQ_API_KEY` or `GEMINI_API_KEY`). Without keys, it falls back to local `faster-whisper` + Google `gtx` + `edge-tts`.

4. Run the server:
   ```powershell
   uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```

5. Open `http://localhost:8000`.

## Deploy (Railway / Render)

This app uses persistent WebSockets, so deploy it to a container host (Render, Railway, or Fly.io) rather than serverless functions:

1. Push this folder to a GitHub repository (`.env` is ignored by `.gitignore`).
2. Create a new Web Service on Render (using `render.yaml`) or Railway (using `Dockerfile`).
3. Add `GROQ_API_KEY` (or `GEMINI_API_KEY`) in the host's environment variables.
4. Open the `https://...` URL on desktop or mobile, install it as a PWA if desired, and share a room link with your call partner.

## Notes for new users

- **Keys:** copy `.env.example` to `.env`. Add `GROQ_API_KEY` (speech-to-text + translation; free tier at console.groq.com). Optional: set `AUTH_SECRET` to a long random string.
- **Accounts:** sign-up is built in. Create two accounts to test a call between two devices.
- **Testing on two devices:** browsers only allow the microphone on `https://` or `localhost`, so a phone needs an HTTPS tunnel to your PC, for example `cloudflared tunnel --url http://127.0.0.1:8000`.
- **Set "I speak" to your language** in the call screen. Auto-detect confuses similar languages (Urdu/Hindi).
- **Use headphones**, otherwise the speaker audio feeds back into the mic.
- **Tuning:** open the app with `?debug=1` to see per-phrase timings. Voice-detection and recognition options are documented in `.env.example`.
- **Turn-taking:** while one person is speaking, the other person's mic is held. Disable with `FLOOR_CONTROL=0`.
