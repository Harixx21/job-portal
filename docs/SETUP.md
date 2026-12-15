# Setup Guide

## Prerequisites

- Python 3.11+
- pip
- Optional MySQL server if you want to use MySQL instead of SQLite

## Local setup

```bash
python -m venv venv
# Windows
venv\Scripts\activate
# macOS/Linux
source venv/bin/activate

python -m pip install -r requirements.txt
cp .env.example .env
# On Windows PowerShell, use: Copy-Item .env.example .env
# Replace the local placeholder SECRET_KEY; keep .env private.
python manage.py migrate
python manage.py runserver
```

The `seed_data` command is optional. It requires three distinct strong local-only passwords in `.env`; see [DEMO_DATA.md](DEMO_DATA.md). The command has no hard-coded demo passwords and refuses to run in production.

## Optional MySQL setup

```sql
CREATE DATABASE jobconnect CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

Then update `.env` with:

```env
DATABASE_ENGINE=django.db.backends.mysql
DB_NAME=jobconnect
DB_USER=root
DB_PASSWORD=your_mysql_password
DB_HOST=127.0.0.1
DB_PORT=3306
```

## Creating an admin account

```bash
python manage.py createsuperuser
```

## Helpful commands

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate
python manage.py test --verbosity 1
python -m pip check
python manage.py runserver
```

## Local media files

Profile photos and company images use `MEDIA_ROOT`. Candidate and application resumes are stored under `PRIVATE_MEDIA_ROOT` (default: `private_media/`), outside the public media tree, and can only be downloaded through permission-checked routes. Do not serve `private_media/` with Django, a web server, or a CDN.

For production, configure a persistent private storage path and a shared Redis cache using `PRIVATE_MEDIA_ROOT` and `REDIS_URL`; see [DEPLOYMENT.md](DEPLOYMENT.md). Existing resumes remain in the legacy media folders and are read through private routes without being moved or deleted automatically.
