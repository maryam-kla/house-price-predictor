"""Start the development server.

Usage:
    python run.py            # http://127.0.0.1:5000
"""

import os

from webapp import create_app

app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    app.run(host="127.0.0.1", port=port, debug=debug)
