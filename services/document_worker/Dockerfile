FROM python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2
WORKDIR /worker
RUN printf '%s\n' 'pypdf==7.2.0 --hash=sha256:5edb9b033dd55cecead9303370e6854c1a3b979669bde1c46024cde0228405b1' \
    | python -m pip install --disable-pip-version-check --no-cache-dir --no-deps --only-binary=:all: --require-hashes -r /dev/stdin
COPY web/vercel-office/scientific_pdf_worker.py services/document_worker/main.py /worker/
USER 65532:65532
ENTRYPOINT ["python", "-I", "-B", "/worker/main.py"]
