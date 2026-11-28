FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.5 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PROJECT_ENVIRONMENT=/opt/venv PATH="/opt/venv/bin:$PATH"
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY src ./src
RUN uv sync --frozen --no-dev
COPY config ./config
# El uid coincide con el del usuario del servidor para poder leer los secretos montados (permiso 600).
ARG APP_UID=1000
RUN useradd --system --uid ${APP_UID} --no-create-home mcp && mkdir /data && chown ${APP_UID} /data
USER mcp
EXPOSE 8780
CMD ["python", "-m", "nexabrief_render_mcp.main"]
