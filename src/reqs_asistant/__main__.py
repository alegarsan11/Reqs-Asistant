import sys

from reqs_asistant.cli import main
from reqs_asistant.web import run_web_app

if len(sys.argv) > 1 and sys.argv[-1] == "web":
    run_web_app()
else:
    sys.exit(main())
