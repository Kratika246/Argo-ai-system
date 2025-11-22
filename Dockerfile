FROM python:3.10-slim
WORKDIR /app
RUN apt-get update && apt-get install -y gcc postgresql-client
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN python -m nltk.downloader punkt stopwords wordnet
COPY . .
EXPOSE 5000
CMD ["python", "api/app.py"]
