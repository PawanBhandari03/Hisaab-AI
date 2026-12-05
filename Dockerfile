# Hisaab AI web app. Works on Railway and Render (both set PORT).
FROM python:3.12-slim

# ffmpeg turns WhatsApp voice notes (Opus/ogg) into WAV for speech-to-text.
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY hisaab hisaab
COPY web web
COPY data data

# A public demo by default: per-visitor books, saved SIE replies, a passcode for anything new.
# Keys (SIE_API_KEY, GEMINI_API_KEY, DATA_GOV_IN_KEY) and DEMO_PASSCODE are set in the host's dashboard.
ENV HOST=0.0.0.0 PORT=8000 DEMO_MODE=1 PYTHONUNBUFFERED=1
EXPOSE 8000
CMD ["python", "-m", "hisaab.app"]
