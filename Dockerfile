FROM python:latest

ENV DEBIAN_FRONTEND=noninteractive

# Update apt and install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3-venv \
    cron \
    vim \
    logrotate \
    systemd \
    gettext \
    postgresql \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
RUN pip install --no-cache-dir \
    postgres \
    django \
    channels \
    social-auth-app-django \
    djangorestframework \
    django_datatables_view \
    django_extensions \
    pandas \
    opensearch-py \
    rucio \
    elasticsearch \
    elasticsearch-dsl \
    scikit-learn \
    humanize \
    Pillow \
    pyyaml \
    kubernetes \
    openshift \
    django-csp \
    psutil

# Set working directory
WORKDIR /app

RUN mkdir -p /var/log/panda_os

COPY src/ /app/
RUN chmod +x /app/start.sh
ENTRYPOINT ["/app/start.sh"]
