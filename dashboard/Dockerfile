# The Smart Vitals dashboard image (built from the repository root). It needs no model and no database: only the API.
FROM python:3.12-slim

WORKDIR /service
COPY dashboard/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY dashboard/ dashboard/

EXPOSE 8080
CMD ["python", "-m", "dashboard.app"]
