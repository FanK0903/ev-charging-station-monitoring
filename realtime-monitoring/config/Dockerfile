FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY code ./code
COPY config ./config
COPY inputs ./inputs
CMD ["python", "-u", "code/pipeline.py", "--short"]
