FROM python:3.11-slim

WORKDIR /app

# Install build tools and deps from local wheels (no network needed)
COPY pkgs/ /tmp/pkgs/
RUN pip install --no-cache-dir --no-index --find-links=/tmp/pkgs flit_core pytest

# Copy click 8.1.8 source and install as editable (no-build-isolation uses already-installed flit_core)
COPY click-src/ /app/click/
RUN pip install --no-cache-dir --no-build-isolation -e /app/click
