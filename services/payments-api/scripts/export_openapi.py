"""Write the API's OpenAPI spec to a file, without starting the server."""

import json
import sys
from pathlib import Path

from payments_api.main import app

out = Path(sys.argv[1])
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(app.openapi(), indent=2) + "\n", encoding="utf-8")
print(f"wrote {out}")
