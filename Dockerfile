# VerifiedDose MCP server over stdio, installed from PyPI.
# docker build -t verifieddose-mcp . && docker run -i --rm verifieddose-mcp
FROM python:3.12-slim

RUN pip install --no-cache-dir verifieddose-mcp==0.1.0 \
    && useradd --create-home --uid 10001 mcp

USER mcp

ENTRYPOINT ["verifieddose-mcp"]
