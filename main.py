"""Start file used by the Wasmer deployment."""
import os
from wsgiref.simple_server import make_server

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "zoo_project.settings")
application = get_wsgi_application()

from django.contrib.staticfiles.handlers import StaticFilesHandler  # noqa: E402

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    make_server("0.0.0.0", port, StaticFilesHandler(application)).serve_forever()