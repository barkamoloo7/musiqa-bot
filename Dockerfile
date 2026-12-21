FROM python:3.11-slim

RUN pip install --no-cache-dir -U yt-dlp -r requirements.txt

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -U yt-dlp -r requirements.txt

COPY . .

CMD ["python", "bot.py"]
