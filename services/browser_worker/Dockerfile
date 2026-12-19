FROM python:3.12-slim-bookworm
WORKDIR /app
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && playwright install --with-deps chromium && useradd -m worker && chmod -R a+rX /ms-playwright
COPY main.py browser_fixture.py ./
USER worker
EXPOSE 8080
CMD ["python","main.py"]
