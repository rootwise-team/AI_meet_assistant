# Bot Recorder Worker Dockerfile — Puppeteer version
FROM node:20-slim

# Install system dependencies (Chromium libs, Xvfb, FFmpeg, PulseAudio, Python for transcription)
RUN apt-get update && apt-get install -y \
    # Python for transcription/summary scripts
    python3 python3-pip \
    # Virtual display & recording
    xvfb \
    ffmpeg \
    pulseaudio \
    x11-utils \
    # Chromium dependencies
    ca-certificates \
    fonts-liberation \
    libasound2 \
    libatk-bridge2.0-0 \
    libatk1.0-0 \
    libcairo2 \
    libcups2 \
    libdbus-1-3 \
    libexpat1 \
    libfontconfig1 \
    libgbm1 \
    libglib2.0-0 \
    libgtk-3-0 \
    libnspr4 \
    libnss3 \
    libpango-1.0-0 \
    libpangocairo-1.0-0 \
    libx11-6 \
    libx11-xcb1 \
    libxcb1 \
    libxcomposite1 \
    libxcursor1 \
    libxdamage1 \
    libxext6 \
    libxfixes3 \
    libxi6 \
    libxrandr2 \
    libxrender1 \
    libxshmfence1 \
    libxss1 \
    libxtst6 \
    wget \
    xdg-utils \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Install Node.js dependencies (Puppeteer downloads bundled Chromium)
COPY package.json .
RUN npm install

# Install Python dependencies (for transcription & summary only)
COPY requirements.txt .
RUN pip install --no-cache-dir --break-system-packages -r requirements.txt

# Copy application files
COPY recorder.js .
COPY transcription.py .
COPY together_ai.py .
COPY entrypoint.sh .

# Fix Windows line endings and make executable
RUN sed -i 's/\r$//' entrypoint.sh && chmod +x entrypoint.sh

# Set environment variables
ENV DISPLAY=:99
ENV PUPPETEER_SKIP_DOWNLOAD=false
ENV NODE_ENV=production

# Set entrypoint
ENTRYPOINT ["/app/entrypoint.sh"]
