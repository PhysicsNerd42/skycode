# The image that learners' code runs in: Python, the science libraries, and the harness.
FROM python:3.12-slim

ENV PIP_NO_CACHE_DIR=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MPLBACKEND=Agg \
    MPLCONFIGDIR=/opt/skycode/mpl \
    OPENBLAS_NUM_THREADS=1 \
    OMP_NUM_THREADS=1 \
    MKL_NUM_THREADS=1

COPY requirements.txt /tmp/requirements.txt
RUN pip install -r /tmp/requirements.txt && rm /tmp/requirements.txt

# Build matplotlib's font cache now, because runs are read-only.
RUN mkdir -p /opt/skycode/mpl && python -c "import matplotlib.pyplot as plt; plt.figure()" \
    && chmod -R a+rX /opt/skycode

COPY harness.py /opt/skycode/harness.py
COPY data /opt/skycode/data
ENV SKYCODE_DATA_DIR=/opt/skycode/data

USER 65534:65534
WORKDIR /tmp
CMD ["python", "-I", "/opt/skycode/harness.py"]
