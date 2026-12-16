# Sharp Offers – Setup (Windows)

## 1) Python install
Install Python 3.11+ and MySQL Server/Workbench if you want MySQL.

## 2) Open this folder in VS Code
Open PowerShell in this folder and run:
```powershell
py -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

## 3) Start quickly with SQLite
The supplied `.env.example` uses SQLite, so no MySQL setup is required for the first test.
Edit `.env` and change `ADMIN_PASSWORD` and `SECRET_KEY`.

## 4) Start website
```powershell
python -m flask --app app run
```
Open http://127.0.0.1:5000
Public offers: http://127.0.0.1:5000
Owner login: http://127.0.0.1:5000/admin/login

Default username in the example is `owner`. Set your own strong password in `.env` before first run.
The app creates the database and initial owner automatically. If you change the owner password after the first database is created, update it through a future password-reset feature or delete the local SQLite database and restart (this deletes saved offers).

## 5) Optional MySQL
In MySQL Workbench, create a database:
```sql
CREATE DATABASE sharp_offers CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```
Then set `DATABASE_URL` in `.env`:
```text
DATABASE_URL=mysql+pymysql://root:YOUR_MYSQL_PASSWORD@localhost/sharp_offers
```
Restart the app.

## Important affiliate notes
- Add the actual tracking URL supplied by your affiliate network in the Affiliate URL field. Do not paste an ordinary product URL if you expect referral credit.
- This starter records clicks only. It cannot know that a visitor purchased or calculate confirmed commission automatically. That requires an approved affiliate network API, conversion report, or postback/webhook integration, which differs by network.
- Add a clear affiliate disclosure and follow each network's rules. Do not promise visitors a discount unless the network confirms it.
- Before public deployment, use HTTPS, a strong SECRET_KEY and admin password, disable debug mode, configure backups, and add rate limiting/CSRF protection.
