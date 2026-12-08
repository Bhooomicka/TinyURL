FROM python:3.12-slim

WORKDIR /app

# Install dependencies first, so this layer is cached when only the code changes
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Listen on all interfaces inside the container so the published port works.
# SECRET_KEY and API_KEY are passed at run time (docker run -e ...), never baked into the image.
ENV HOST=0.0.0.0 PORT=5001
EXPOSE 5001

CMD ["python", "app.py"]
