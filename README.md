# vedaaai — local development

1. create a virtualenv: `python -m venv venv` and activate it.
2. `pip install -r requirements.txt`
3. set `FLASK_APP=app.py` and optionally `FLASK_ENV=development`
4. `flask run` or `python app.py`
 
Open http://127.0.0.1:5000

Default DB and sample data are created automatically if missing. Use the admin panel by creating a user via /register and updating their `is_admin` flag in the database (sqlite browser) or modify `app.py` to create a default admin on first run.
