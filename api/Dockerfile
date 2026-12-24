# TaskHub API - build stage: install dependencies into a virtual environment
FROM python:3.12-slim AS build
RUN python -m venv /opt/venv
COPY requirements.txt /tmp/requirements.txt
RUN /opt/venv/bin/pip install --no-cache-dir --require-hashes -r /tmp/requirements.txt \
 && /opt/venv/bin/pip uninstall --yes pip          # the product does not need pip at run time (Chapter 15)

# Runtime stage: no pip cache, no build tools, no root
FROM python:3.12-slim
RUN python -m pip uninstall --yes --root-user-action=ignore pip \
 && useradd --uid 10001 --user-group --no-create-home --shell /usr/sbin/nologin taskhub \
 && mkdir -p /data/uploads && chown taskhub:taskhub /data/uploads
COPY --from=build /opt/venv /opt/venv
COPY app /app/app
WORKDIR /app
ENV PATH=/opt/venv/bin:$PATH PYTHONDONTWRITEBYTECODE=1
USER 10001
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
