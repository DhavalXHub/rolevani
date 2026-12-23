"""Serve the API for a local security scan, with request limits lifted so that the scanner reaches the code behind them."""
import json
import sys

import uvicorn

from main import app
from rolevani import guard

if __name__ == "__main__":
    if sys.argv[1:] == ["describe"]:
        print(json.dumps(app.openapi()))
    else:
        guard.LIMITS.update({name: (1_000_000, 1_000_000, 86_400) for name in guard.LIMITS})
        uvicorn.run(app, port=8123, log_level="warning")
