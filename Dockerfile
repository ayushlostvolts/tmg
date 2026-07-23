# Use Python 3.11 slim image for production deployment
FROM python:3.11-slim

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    DEBIAN_FRONTEND=noninteractive

# Install system dependencies for Playwright, PostgreSQL, and build utilities
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    curl \
    git \
    wget \
    gnupg \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Install Playwright browser binaries and OS dependencies
RUN python -m playwright install chromium
RUN python -m playwright install-deps chromium

# Copy application source code
COPY . .

# Default command runs the Swarm daemon
CMD ["python", "-m", "src.main", "--daemon"]
