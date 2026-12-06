"""Local development runner.

psycopg's async support requires the selector event loop on Windows. Uvicorn
accepts an explicit loop factory, which is required because it otherwise picks
the Proactor loop on Windows.

Usage (from the backend directory):
    .venv\\Scripts\\python.exe run_dev.py
"""

import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host="127.0.0.1",
        port=8000,
        loop="app.core.loop:selector_loop_factory",
    )
