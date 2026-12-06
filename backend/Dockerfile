FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
    && useradd --create-home --uid 10001 --shell /usr/sbin/nologin app

COPY app ./app
COPY gunicorn.py ./
COPY entrypoint.py ./

RUN mkdir -p /logs && chown app:app /logs

ENV PYTHONUNBUFFERED=1
ENV FLASK_APP=app.main:app

EXPOSE 8000

ENTRYPOINT ["python", "/app/entrypoint.py"]
CMD ["gunicorn", "-c", "gunicorn.py", "app.main:app"]
