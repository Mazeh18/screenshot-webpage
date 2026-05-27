from pathlib import Path
import pytest
import threading
import http.server
import socketserver
import asyncio


FIXTURES = Path(__file__).parent / "fixtures"


class SimpleHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    """HTTP request handler that serves fixture files."""

    base_path = FIXTURES

    def do_GET(self):
        """Handle GET requests."""
        path = self.path.lstrip('/')
        file_path = self.base_path / path

        if not file_path.exists():
            self.send_error(404, "File not found")
            return

        try:
            content = file_path.read_text(encoding="utf-8")
            self.send_response(200)
            self.send_header("Content-type", "text/html")
            self.send_header("Content-length", len(content))
            self.end_headers()
            self.wfile.write(content.encode("utf-8"))
        except Exception as e:
            self.send_error(500, str(e))

    def log_message(self, format, *args):
        """Suppress logging."""
        pass


# Patch asyncio and Playwright to allow nested event loops
import asyncio.base_events
from playwright.sync_api import _context_manager

# Patch 1: Allow nested event loops in asyncio
_original_check_running = asyncio.base_events.BaseEventLoop._check_running

def _patched_check_running(self):
    """
    Patched version that allows nested event loops for Playwright compatibility.
    """
    if self.is_running():
        raise RuntimeError('This event loop is already running')
    # Skip the check for other running loops - allow nested loops for Playwright

asyncio.base_events.BaseEventLoop._check_running = _patched_check_running

# Patch 2: Skip the is_running() check in Playwright's __enter__
_original_enter = _context_manager.PlaywrightContextManager.__enter__

def _patched_enter(self):
    """
    Patched __enter__ that skips the is_running() check.
    """
    try:
        self._loop = asyncio.get_running_loop()
    except RuntimeError:
        self._loop = asyncio.new_event_loop()
        self._own_loop = True

    # Skip the is_running() check that causes the error
    # if self._loop.is_running():
    #     raise Error(...)

    # If the loop is running, create a new one
    if self._loop.is_running():
        new_loop = asyncio.new_event_loop()
        asyncio.set_event_loop(new_loop)
        self._loop = new_loop
        self._own_loop = True

    # Continue with original logic
    def greenlet_main():
        self._loop.run_until_complete(self._connection.run_as_sync())

    dispatcher_fiber = _context_manager.MainGreenlet(greenlet_main)

    self._connection = _context_manager.Connection(
        dispatcher_fiber,
        _context_manager.create_remote_object,
        _context_manager.PipeTransport(self._loop),
        self._loop,
    )

    g_self = _context_manager.greenlet.getcurrent()

    def callback_wrapper(channel_owner):
        playwright_impl = _context_manager.cast(_context_manager.Playwright, channel_owner)
        self._playwright = _context_manager.SyncPlaywright(playwright_impl)
        g_self.switch()

    self._connection.call_on_object_with_known_name("Playwright", callback_wrapper)
    dispatcher_fiber.switch()

    playwright = self._playwright
    playwright.stop = self.__exit__
    return playwright

_context_manager.PlaywrightContextManager.__enter__ = _patched_enter


@pytest.fixture
def serve_fixture():
    """
    Return a function url_for(filename) that serves files from tests/fixtures
    using a simple threading HTTP server (no asyncio, compatible with Playwright sync API).
    """
    # Create and start server in a background thread
    server = socketserver.TCPServer(("127.0.0.1", 0), SimpleHTTPRequestHandler)
    port = server.server_address[1]
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()

    def _url_for(filename: str) -> str:
        return f"http://127.0.0.1:{port}/{filename}"

    yield _url_for

    server.shutdown()
    server.server_close()


@pytest.fixture
def httpserver():
    """Dummy httpserver fixture for compatibility."""
    class DummyHTTPServer:
        pass
    return DummyHTTPServer()
