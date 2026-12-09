FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN groupadd -g 10001 office && useradd -u 10001 -g office -M -s /usr/sbin/nologin office \
    && install -d -m 0700 -o office -g office /data \
    && touch /data/.keep && chown office:office /data/.keep
WORKDIR /app
COPY services/search_engine /app/services/search_engine
USER 10001:10001
EXPOSE 8765
CMD ["python","-m","services.search_engine.server","--db","/data/index.sqlite","--container-bind"]
