FROM python:3.13.18-slim
LABEL org.opencontainers.image.title="Curator" \
      org.opencontainers.image.description="Keeps a separate Kids library on Plex, Jellyfin or Emby" \
      org.opencontainers.image.source="https://github.com/plainthreatlabs/curator" \
      org.opencontainers.image.licenses="MIT"
RUN pip install --no-cache-dir anthropic==2.14.0 pydantic==2.14.4 pillow==13.0.0 tzdata==2026.6
# /data belongs to Curator's user, so a named volume mounted there is writable without a chown.
RUN mkdir /data /config && chown 911:911 /data
COPY pagekit.py updates.py curator.py mediaserver.py firstrun.py demo.py /app/
COPY fonts/ /app/fonts/
WORKDIR /app
USER 911:911
EXPOSE 8080
VOLUME /data
HEALTHCHECK --interval=60s --timeout=10s --retries=3 --start-period=60s \
  CMD ["python3", "-c", "import urllib.request,sys;sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8080/health',timeout=3).status<400 else 1)"]
CMD ["python", "-u", "/app/curator.py"]
