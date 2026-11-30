FROM python:3.13-alpine3.23
WORKDIR ~/
COPY . .
RUN python -m pip install -r requirements.txt
CMD ["python", "-m", "streamlit", "run", "app.py", "--server.address", "0.0.0.0"]