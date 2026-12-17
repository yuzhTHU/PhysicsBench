"""Host end of the only network channel mounted into the solver namespace."""
import json
import secrets
import socketserver
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler
from urllib.error import HTTPError
from urllib.parse import urlsplit


# Only client-executed tool declarations. Hosted search, remote MCP and
# provider plugins would defeat the offline benchmark.
def local_tools(tools):
    return all(t.get("type", "function") in {"function", "custom", "namespace", "tool_search"}
               and local_tools(t.get("tools", [])) for t in tools)


def offline_request(body):
    if not isinstance(body, dict) or not local_tools(body.get("tools", [])):
        return False
    if any(body.get(k) for k in ("plugins", "web_search_options", "mcp_servers", "remote_mcp", "previous_response_id",
                                 "conversation", "background", "models", "transforms")):
        return False
    # Providers may fetch remote input images, documents or files themselves.
    # Local data URLs are fine; prose inside text fields remains ordinary input.
    def references(value):
        if isinstance(value, list):
            return any(references(v) for v in value)
        if isinstance(value, dict):
            if any(k in value for k in ("file_id", "file_url", "server_url")) or value.get("type") == "url":
                return True
            if "image_url" in value:
                img = value["image_url"]
                address = img.get("url", "") if isinstance(img, dict) else img
                if not isinstance(address, str) or not address.startswith("data:"):
                    return True
            return any(references(v) for v in value.values())
        return False
    return not references(body.get("input", [])) and not references(body.get("messages", []))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        if self.server.token and self.headers.get("Authorization") != "Bearer " + self.server.token:
            self.send_error(401)
            return
        endpoint = urlsplit(self.path).path.removeprefix("/v1/").strip("/")
        if endpoint not in {"messages", "responses", "chat/completions"}:
            self.send_error(404)
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 16 * 1024 * 1024:
                self.send_error(413)
                return
            body = json.loads(self.rfile.read(length))
            tools = body.get("tools", []) if isinstance(body, dict) else []
            domains = self.server.web_domains
            search = [tool for tool in tools if tool.get("type") in {"web_search", "web_search_preview"}] if domains is not None else []
            checked = {**body, "tools": [tool for tool in tools if tool not in search]} if search else body
            if not offline_request(checked):
                self.send_error(403, "Only local tools allowed")
                return
            for tool in search:
                tool["type"] = "web_search"
                if domains:
                    tool["filters"] = {"allowed_domains": list(domains)}
            with self.server.budget_lock:
                if self.server.calls >= self.server.limit:
                    self.server.exhausted = True
                    self.send_error(429, "Inference call budget exhausted")
                    return
                self.server.calls += 1
            try:
                response = self.server.provider.request(endpoint, body)
            except HTTPError as err:
                response = err
            with response:
                self.send_response(response.status)
                self.send_header("Content-Type", response.headers.get("Content-Type", "application/json"))
                self.end_headers()
                while chunk := response.read1(65536):
                    self.wfile.write(chunk)
                    self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass
        except (ValueError, OSError, TypeError, AttributeError) as err:
            self.send_error(502, type(err).__name__)


class Server(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True


@contextmanager
def _serve(server, provider, limit, token=None, web_domains=None):
    with server:
        server.exhausted = False
        server.budget_lock = threading.Lock()
        server.token = token
        server.web_domains = web_domains
        server.provider, server.limit, server.calls = provider, limit, 0
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join()


def relay(path, provider, limit):
    return _serve(Server(str(path), Handler), provider, limit)


@contextmanager
def codex_gateway(provider, limit=120, *, web_domains=None):
    """Expose the model to a host-side Codex process without exposing the gateway key."""
    server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    token = secrets.token_urlsafe(24)
    base = f"http://127.0.0.1:{server.server_address[1]}/v1"
    with _serve(server, provider, limit, token, web_domains):
        yield codex_route_args(base), {"BENCH_TOKEN": token}


def codex_route_args(base):
    return ["-c", 'model_provider="bench"', "-c", 'model_providers.bench.name="PhysicsBench"',
            "-c", "model_providers.bench.base_url=" + json.dumps(base),
            "-c", 'model_providers.bench.wire_api="responses"',
            "-c", 'model_providers.bench.env_key="BENCH_TOKEN"']
