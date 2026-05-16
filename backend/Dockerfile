FROM python:3.12-slim

# Install uv for fast dependency management
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

# Copy dependency files
COPY requirements.txt .

# Install dependencies
RUN uv pip install --system -r requirements.txt

# Copy source code
COPY . .

# Ensure static directories exist
RUN mkdir -p static/cards

# Expose the API port
EXPOSE 8080

# Run the FastAPI application
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
