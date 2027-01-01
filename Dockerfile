FROM python:3.12-alpine
WORKDIR /app
COPY server.py updater.py smb2.py lyrics_online.py index.html admin.html alt.js alt.css sw.js manifest.webmanifest favicon.png tingting-192.png tingting-512.png tingting-maskable-512.png tingting-touch-180.png ./
ENV MUSIC_DIR=/music BOOKS_DIR=/books DATA_DIR=/app/data PORT=28884 BINDS=0.0.0.0
EXPOSE 28884
CMD ["python3", "server.py"]
