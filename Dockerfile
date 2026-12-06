# Use a base image with system dependencies pre-installed to avoid missing libs
FROM python:3.10-slim

# Install system dependencies required by Playwright (Chromium)
# Added libatomic1 to fix "libatomic.so.1" error
RUN apt-get update && apt-get install -y \
    wget \
    unzip \
    fonts-liberation \
    fonts-noto-color-emoji \
    libatomic1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy requirements and install Python packages
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Install Playwright browsers (Chromium)
RUN playwright install chromium

# Copy the rest of the application code
COPY . .

# Run the main script
CMD ["python", "main.py"]
