FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
RUN addgroup --system app && adduser --system --ingroup app app
COPY requirements.txt .

RUN python -m pip install --no-cache-dir --upgrade "pip>=26.2.0"

RUN python -m pip install --no-cache-dir -r requirements.txt

RUN python -m pip install --no-cache-dir --force-reinstall "setuptools>=84.1.0"

RUN python -c "import setuptools; print('Setuptools version:', setuptools.__version__)"
COPY app ./app
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=15s --retries=3 CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/live')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
