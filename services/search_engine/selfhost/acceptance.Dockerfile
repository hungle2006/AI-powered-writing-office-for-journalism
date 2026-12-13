ARG BASE_IMAGE
FROM ${BASE_IMAGE}
RUN python -m pip install --no-cache-dir playwright==1.66.0
COPY offline_render.py /opt/office/offline_render.py
ENTRYPOINT ["python","/opt/office/offline_render.py"]
