# syntax=docker/dockerfile:1
FROM python:3.12-slim

LABEL org.opencontainers.image.title="PDF Editor" \
      org.opencontainers.image.description="Batch image-to-PDF converter with a CLI dashboard" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.authors="Kassam Dakhlalah"

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# Install dependencies first so this layer is cached across source changes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Application source.
COPY . .

# Mount your images at /data/input and collect PDFs from /data/output.
VOLUME ["/data"]

# Default run shows the self-contained showcase. Override the command to convert
# real folders, e.g.:
#   docker run --rm -v "$PWD/in:/data/input" -v "$PWD/out:/data/output" \
#       pdf-editor img_to_pdf.py --input /data/input --output /data/output --merge out.pdf
ENTRYPOINT ["python"]
CMD ["dashboard.py", "--demo"]
