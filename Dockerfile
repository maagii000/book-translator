FROM python:3.10-slim

# Install required system dependencies for PDF parsing (e.g., pdf2image, Poppler, OpenCV)
RUN apt-get update && apt-get install -y \
    libgl1-mesa-glx \
    libglib2.0-0 \
    poppler-utils \
    fonts-noto \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Copy python requirements
COPY python/requirements.txt ./python/requirements.txt

# Install Python dependencies
RUN pip install --no-cache-dir -r python/requirements.txt

# Copy the entire python directory
COPY python ./python

# By default, main.py looks for .env.local one level above python/ directory
# We'll copy an env file if available or rely on Docker Compose
COPY .env.local ./.env.local

# Run the FastAPI server natively via uvicorn
# Render.com assigns dynamic port to $PORT, local uses 8000
WORKDIR /app/python
CMD uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 4
