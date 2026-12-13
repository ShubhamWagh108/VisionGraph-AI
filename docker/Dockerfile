FROM python:3.11-slim

WORKDIR /platform

# Install system deps for sentence-transformers
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY ../requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the full application package
COPY ../app ./app

EXPOSE 8501

# Run from project root so `from app.X import Y` resolves correctly
CMD ["streamlit", "run", "app/main.py", \
     "--server.address", "0.0.0.0", \
     "--server.port", "8501"]
