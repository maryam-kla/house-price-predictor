"""WSGI entry point used by production servers such as Gunicorn.

    gunicorn wsgi:app
"""

from webapp import create_app

app = create_app()
