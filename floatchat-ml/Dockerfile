FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN python -m compileall -q . \
 && useradd --system --uid 10001 app \
 && mkdir /data && chown app /data
ENV ARGO_DATA_DIR=/data ARGO_HOST=0.0.0.0 PYTHONUNBUFFERED=1
USER 10001
EXPOSE 8000 8001
CMD ["bash", "start.sh"]
