FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY api/ api/
COPY libs/ libs/
CMD ["gunicorn", "--workers=1", "--bind", "0.0.0.0:5000", "api.spotify:app"]
