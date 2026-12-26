# Build a self-contained wheel, then run it in a minimal non-root image.
FROM python:3.13-slim AS builder

WORKDIR /build
COPY pyproject.toml README.md ./
COPY cuson ./cuson
RUN python -m pip wheel --no-cache-dir --no-deps --wheel-dir /wheels .

FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN groupadd --gid 10001 cuson \
    && useradd --uid 10001 --gid 10001 --create-home \
       --shell /usr/sbin/nologin cuson

COPY --from=builder /wheels /wheels
RUN python -m pip install --no-cache-dir --no-deps /wheels/cuson-*.whl \
    && rm -rf /wheels

WORKDIR /workspace
USER 10001:10001

LABEL org.opencontainers.image.title="CUSON" \
      org.opencontainers.image.description="Offline connected urban infrastructure scenario simulator"

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD ["cuson", "--version"]

ENTRYPOINT ["cuson"]
