FROM python:3.10-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    libglib2.0-0 libsm6 libxext6 libxrender-dev libgomp1 wget \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py .

# Download model từ Hugging Face lúc build
ARG MODEL_URL
RUN wget -O best.pt "$MODEL_URL"

EXPOSE 8000

CMD ["python", "main.py"]