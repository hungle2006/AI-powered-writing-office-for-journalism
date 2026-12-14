FROM docker.io/searxng/searxng@sha256:649ac027b32c7175cd21f7dfb52d2aac208a4366d8fdb5df9861320b8c377581
COPY selfhost/settings.yml /etc/searxng/settings.yml
COPY render_pilot/pilot.py /opt/office-render/pilot.py
ENV PORT=10000
EXPOSE 10000
ENTRYPOINT ["python3", "/opt/office-render/pilot.py"]
