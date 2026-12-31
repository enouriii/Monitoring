FROM python:3.12-slim

# La commande ping n'existe pas dans l'image slim
RUN apt-get update \
    && apt-get install -y --no-install-recommends iputils-ping \
    && rm -rf /var/lib/apt/lists/*

ENV PYTHONUNBUFFERED=1
WORKDIR /app

# Copié seul d'abord : Docker réutilise le cache si les dépendances ne changent pas
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Ne pas exécuter le programme en administrateur (root)
RUN useradd --create-home moniteur && chown -R moniteur /app
USER moniteur

# docker stop enverra l'équivalent de Ctrl+C, pour un arrêt propre
STOPSIGNAL SIGINT

CMD ["python", "main.py", "--intervalle", "60"]