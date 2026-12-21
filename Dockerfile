FROM python:3.11-slim

# FFmpeg va Node.js ni o'rnatamiz
RUN apt-get update && apt-get install -y ffmpeg nodejs npm

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -U yt-dlp -r requirements.txt

COPY . .

CMD ["python", "bot.py"]
