FROM python:3.12-slim
WORKDIR /app
COPY webhook.py /app/webhook.py
EXPOSE 8080
CMD ["python3", "webhook.py"]
