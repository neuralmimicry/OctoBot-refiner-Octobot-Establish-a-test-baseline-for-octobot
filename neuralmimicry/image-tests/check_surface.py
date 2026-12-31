"""Run inside a started standalone container: only the web interface listens,
the mobile and node API surface is absent, and no package index was needed.

    podman exec -i CONTAINER python - < check_surface.py
"""
import http.client
import socket

WEB_PORT = 5001
# registered by OctoBot 3.0.0's node API only
ABSENT_PATHS = (
    "/mobile",
    "/mobile/",
    "/mobile/index.html",
    "/api/v1/mobile-ui/status",
    "/api/v1/mobile-ui/check",
    "/api/v1/mobile-ui/first-run/status",
)
ABSENT_POST_PATHS = ("/api/v1/mobile-ui/install", "/api/v1/mobile-ui/first-run/install")
LISTEN = "0A"


def listening_ports() -> set[int]:
    ports = set()
    for table in ("/proc/net/tcp", "/proc/net/tcp6"):
        try:
            with open(table, encoding="ascii") as sockets:
                rows = [line.split() for line in sockets.readlines()[1:]]
        except FileNotFoundError:
            continue
        ports.update(int(row[1].rsplit(":", 1)[1], 16) for row in rows if row[3] == LISTEN)
    return ports


def status(method: str, path: str) -> int:
    connection = http.client.HTTPConnection("127.0.0.1", WEB_PORT, timeout=10)
    try:
        connection.request(method, path)
        return connection.getresponse().status
    finally:
        connection.close()


def main() -> None:
    ports = listening_ports()
    assert ports == {WEB_PORT}, f"listening ports: {sorted(ports)}"
    for port in (8000, 5002):
        with socket.socket() as probe:
            probe.settimeout(2)
            assert probe.connect_ex(("127.0.0.1", port)) != 0, f"port {port} accepts connections"
    served = {
        f"{method} {path}": code
        for method, paths in (("GET", ABSENT_PATHS), ("POST", ABSENT_POST_PATHS))
        for path in paths
        if (code := status(method, path)) not in (404, 405)
    }
    assert not served, f"unexpected routes answer: {served}"
    assert status("GET", "/api/ping") == 200
    import langchain_openai  # baked into the image, not installed at start

    assert langchain_openai.__file__.startswith("/opt/venv/"), langchain_openai.__file__
    print(f"only port {WEB_PORT} listens; mobile and node API routes are absent")


main()
