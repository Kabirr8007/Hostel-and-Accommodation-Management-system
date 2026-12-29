# Hostel Management System

## Environment setup

Windows PowerShell:

```powershell
& .\venv\Scripts\Activate.ps1
$env:SECRET_KEY = "replace-with-a-long-random-secret"
& .\venv\Scripts\python.exe .\app.py
```

`SECRET_KEY` is optional for development. If omitted, the app uses
`fallback-dev-key`. Set a long random value in production.

The SQLite database is `database.db` in the project root. `create_app()` creates
the schema automatically. Running `app.py` directly also seeds the dummy
admin/warden/student accounts and sample rooms/complaints with `INSERT OR IGNORE`.

## Run tests

```powershell
& .\venv\Scripts\python.exe -m py_compile .\app.py .\db.py .\routes\*.py .\utils\*.py
```
