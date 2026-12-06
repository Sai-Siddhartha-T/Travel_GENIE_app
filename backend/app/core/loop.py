"""Event-loop factory for psycopg async compatibility.

psycopg's async driver cannot run on the Windows ``ProactorEventLoop``. Uvicorn
0.36+ selects the loop through an explicit factory, so setting the asyncio
policy alone is not enough when starting the server.

Uvicorn calls a custom factory with no arguments and expects a loop instance.
"""

import asyncio


def selector_loop_factory() -> asyncio.AbstractEventLoop:
    """Create the selector-based event loop used by uvicorn and tests."""
    return asyncio.SelectorEventLoop()
