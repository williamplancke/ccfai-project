FROM python:3.13-alpine3.23
WORKDIR ~/
COPY handler.py .
COPY requirements.txt .
COPY Sensors .
RUN mkdir Inference
COPY Inference/cat_detection.py Inference/cat_detection.py
RUN python -m pip install -r requirements.txt
CMD ["python", "handler.py"]
