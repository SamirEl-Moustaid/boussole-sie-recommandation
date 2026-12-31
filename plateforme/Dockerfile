FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV DOSSIER_DONNEES=/data MODE=terrain
# Stockage persistant à monter sur /data (volume Railway, disque Render ou docker compose).
EXPOSE 8000
# Un seul processus : le tampon fédéré et le cache vivent en mémoire. --no-access-log : aucun pseudonyme dans les journaux.
CMD ["sh", "-c", "uvicorn app:app --host 0.0.0.0 --port ${PORT:-8000} --no-access-log"]
