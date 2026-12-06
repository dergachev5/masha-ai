ARG AIRFLOW_VERSION=3.2.2
FROM apache/airflow:${AIRFLOW_VERSION}

# Install MASHA's dependencies on top of the official image, pinned against
# Airflow's constraints where they overlap.
COPY --chown=airflow:root pyproject.toml README.md /opt/masha/
COPY --chown=airflow:root src /opt/masha/src
RUN pip install --no-cache-dir /opt/masha
