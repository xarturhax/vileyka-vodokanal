FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:${PATH}"
COPY requirements.txt .
RUN --mount=type=bind,source=docker/wheels,target=/wheels \
    if ls /wheels/*.whl >/dev/null 2>&1; then export PIP_NO_INDEX=1; fi && \
    pip install --disable-pip-version-check --timeout 180 --no-cache-dir \
    --find-links=/wheels --require-hashes -r requirements.txt
COPY manage.py pyproject.toml ./
RUN install -d -m 700 -o 10001 -g 10001 /data/originals && python -c "import ctypes; ctypes.CDLL('libseccomp.so.2')"
COPY documents documents
COPY assistant assistant
COPY accounts accounts
COPY config config
COPY staff_portal staff_portal
COPY public_portal public_portal
COPY templates templates
COPY static static
COPY scripts scripts
COPY tests tests
USER 10001:10001
ENV RUFF_NO_CACHE=true OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000", "--noreload", "--nostatic"]
