FROM python:3.10-slim

WORKDIR /app

# Install ALL necessary system dependencies for Playwright/Chromium
# Using 'apt-get install -y' with a long list ensures we get everything
RUN apt-get update && apt-get install -y \
    --no-install-recommends \
    wget \
    unzip \
    fonts-liberation \
    fonts-noto-color-emoji \
    libnss3 \
    libatk1.0-0 \
    libatk-bridge2.0-0 \
    libcups2 \
    libdrm2 \
    libxkbcommon0 \
    libxcomposite1 \
    libxdamage1 \
    libxrandr2 \
    libgbm1 \
    libpango-1.0-0 \
    libcairo2 \
    libasound2 \
    libxi6 \
    libxrender1 \
    libgtk-3-0 \
    libgdk-pixbuf2.0-0 \
    libglib2.0-0 \
    libx11-6 \
    libxext6 \
    libxfixes3 \
    libxss1 \
    libxtst6 \
    libxau6 \
    libxdmcp6 \
    libxcb1 \
    libxdmcp6 \
    libx11-xcb1 \
    libxcb-dri3-0 \
    libxcb-glx0 \
    libxcb-present0 \
    libxcb-randr0 \
    libxcb-shape0 \
    libxcb-shm0 \
    libxcb-sync1 \
    libxcb-xfixes0 \
    libxcb-xkb1 \
    libxkbcommon0 \
    libxshmfence1 \
    libxxf86vm1 \
    libgl1 \
    libglx0 \
    libegl1 \
    libwayland-client0 \
    libwayland-server0 \
    libx11-xcb1 \
    libxcomposite1 \
    libxcursor1 \
    libxdamage1 \
    libxfixes3 \
    libxi6 \
    libxinerama1 \
    libxrandr2 \
    libxrender1 \
    libxslt1.1 \
    libxss1 \
    libxtst6 \
    libzstd1 \
    libdbus-1-3 \
    libdouble-conversion3 \
    libevent-2.1-7 \
    libglib2.0-0 \
    libicu70 \
    libjpeg62-turbo \
    libopenjp2-7 \
    libopus0 \
    libpng16-16 \
    libpulse0 \
    libsndfile1 \
    libvpx7 \
    libwebp6 \
    libwoff1 \
    libxml2 \
    libxslt1.1 \
    libyaml-0-2 \
    zlib1g \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Install Playwright browsers
RUN playwright install chromium

# Copy application code
COPY . .

CMD ["python", "main.py"]
