FROM python:3.12-slim-bookworm
WORKDIR /worker
RUN python -m pip install --disable-pip-version-check --no-cache-dir --no-deps pypdf==7.2.0
COPY web/vercel-office/scientific_pdf_worker.py services/document_worker/main.py /worker/
USER 65532:65532
ENTRYPOINT ["python", "-I", "-B", "/worker/main.py"]
