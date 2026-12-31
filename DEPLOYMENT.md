# Deploiement MovieGo sur VPS Linux

Cette procedure cible Ubuntu/Debian, PostgreSQL local au VPS, Gunicorn et Nginx avec TLS. Remplacer `api.example.com`, les chemins et les mots de passe par les valeurs reelles. Ne pas mettre `.env` dans Git.

## 1. Installer le systeme et PostgreSQL

```bash
sudo apt update
sudo apt install -y python3-venv python3-pip postgresql postgresql-contrib nginx
sudo -u postgres createuser --pwprompt moviego
sudo -u postgres createdb --owner=moviego moviego
```

Creer un compte systeme dedie et placer le code dans `/opt/moviego/app` (deploiement Git ou copie du depot). Conserver les medias utilisateurs dans `/var/lib/moviego/media`, en dehors des mises a jour du code.

```bash
sudo adduser --system --group --home /opt/moviego moviego
sudo mkdir -p /opt/moviego/app /var/lib/moviego/media /var/lib/moviego/staticfiles
sudo chown -R moviego:moviego /opt/moviego /var/lib/moviego
```

## 2. Installer Python et configurer l'environnement

```bash
cd /opt/moviego/app
sudo -u moviego python3 -m venv .venv
sudo -u moviego .venv/bin/pip install --upgrade pip
sudo -u moviego .venv/bin/pip install -r requirements.txt
sudo -u moviego cp .env.example .env
sudo chmod 600 .env
sudo chown moviego:moviego .env
```

Remplir `.env` avec les valeurs de production (sans guillemets):

```dotenv
DEBUG=False
DJANGO_SECRET_KEY=une-cle-aleatoire-longue-et-unique
DJANGO_ALLOWED_HOSTS=api.example.com
DB_ENGINE=postgresql
DB_NAME=moviego
DB_USER=moviego
DB_PASSWORD=mot-de-passe-postgresql
DB_HOST=127.0.0.1
DB_PORT=5432
CORS_ALLOWED_ORIGINS=https://app.example.com
CSRF_TRUSTED_ORIGINS=https://api.example.com,https://app.example.com
MEDIA_ROOT=/var/lib/moviego/media
STATIC_ROOT=/var/lib/moviego/staticfiles
BREVO_SMTP_USER=...
BREVO_SMTP_PASSWORD=...
DEFAULT_FROM_EMAIL=noreply@example.com
```

`CORS_ALLOWED_ORIGINS` n'est necessaire que pour Flutter Web ou un autre client navigateur. Les applications Flutter Android/iOS natives ne sont pas soumises a CORS. En debug local, les origines localhost avec n'importe quel port sont autorisees par defaut. En production, declarer les origines HTTPS exactes, separees par des virgules, sans `/` final. `DJANGO_ALLOWED_HOSTS` contient le nom d'hote de l'API, pas le schema `https://`.

## 3. Migrations et fichiers statiques

```bash
cd /opt/moviego/app
sudo -u moviego .venv/bin/python manage.py check --deploy
sudo -u moviego .venv/bin/python manage.py migrate --noinput
sudo -u moviego .venv/bin/python manage.py collectstatic --noinput
sudo -u moviego .venv/bin/python manage.py createsuperuser
```

`check --deploy` peut afficher des conseils de securite a traiter avant l'ouverture publique. Les migrations creent le schema PostgreSQL; elles ne transferent pas automatiquement les donnees du SQLite local.

## 4. Service Gunicorn

Creer `/etc/systemd/system/moviego.service`:

```ini
[Unit]
Description=MovieGo Django API
After=network.target postgresql.service

[Service]
User=moviego
Group=moviego
WorkingDirectory=/opt/moviego/app
EnvironmentFile=/opt/moviego/app/.env
ExecStart=/opt/moviego/app/.venv/bin/gunicorn config.wsgi:application --bind 127.0.0.1:8000 --workers 3 --timeout 60
Restart=on-failure
RestartSec=5
PrivateTmp=true

[Install]
WantedBy=multi-user.target
```

Activer et verifier:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now moviego
sudo systemctl status moviego
sudo journalctl -u moviego -n 100 --no-pager
```

## 5. Nginx, HTTPS et medias

Configurer DNS pour pointer `api.example.com` vers le VPS et ouvrir les ports 80/443. Exemple de bloc Nginx (le certificat TLS est a installer avant d'activer `listen 443 ssl`):

```nginx
server {
    listen 80;
    server_name api.example.com;
    client_max_body_size 10m;

    location /media/ {
        alias /var/lib/moviego/media/;
    }

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Configurer le certificat TLS (par exemple avec Certbot), puis forcer la redirection HTTP vers HTTPS dans Nginx. Django met `SECURE_SSL_REDIRECT=True` par defaut quand `DEBUG=False`; Nginx fournit `X-Forwarded-Proto` pour que Django detecte HTTPS. Les fichiers statiques sont servis par WhiteNoise apres `collectstatic`; Nginx sert les medias persistants.

## 6. Configuration Flutter

Utiliser `https://api.example.com` comme URL de base, puis ajouter les chemins `/api/...` documentes dans `api.md`. Ne jamais integrer de secrets serveur dans l'application mobile. Pour les photos, envoyer `multipart/form-data`; les URLs de media retournees par l'API sont servies sous le meme domaine.

En local, garder `DB_ENGINE=sqlite` dans le `.env` de developpement. L'URL API depend du client: Android emulator `http://10.0.2.2:8000`, iOS simulator `http://127.0.0.1:8000`, telephone physique `http://IP_DU_PC:8000`. Faire ecouter Django sur `0.0.0.0:8000` pour un telephone physique. Flutter Web doit avoir son origine exacte dans `CORS_ALLOWED_ORIGINS`.

## 7. Mise a jour et sauvegardes

Pour une mise a jour, deployer le nouveau code, installer les dependances, executer `migrate`, `collectstatic`, puis redemarrer le service. Sauvegarder PostgreSQL regulierement avec `pg_dump` et inclure `/var/lib/moviego/media` dans la sauvegarde; tester la restauration. Exemple de sauvegarde SQL:

```bash
sudo -u postgres pg_dump -Fc moviego > /chemin-de-sauvegarde/moviego.dump
```
