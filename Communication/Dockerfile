FROM python:3.13-alpine3.23
WORKDIR ~/
COPY iot_hub_service.py .
COPY requirements.txt .
RUN python -m pip install -r requirements.txt
CMD ["python", "iot_hub_service.py"]
