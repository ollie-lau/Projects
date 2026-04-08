import http.server
import socket
import socketserver
import threading
import webbrowser
from pathlib import Path


HOST = "127.0.0.1"
ROOT = Path(__file__).resolve().parent


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        return


class ReusableTCPServer(socketserver.TCPServer):
    allow_reuse_address = True


def get_free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((HOST, 0))
        return sock.getsockname()[1]


def run_server(port):
    handler = lambda *args, **kwargs: QuietHandler(*args, directory=str(ROOT / "static"), **kwargs)
    with ReusableTCPServer((HOST, port), handler) as httpd:
        print(f"Serving hike map at http://{HOST}:{port}")
        print("Press Ctrl+C to stop the server.")
        httpd.serve_forever()


def main():
    data_dir = ROOT / "data"
    static_dir = ROOT / "static"
    port = get_free_port()

    if not data_dir.exists():
        raise FileNotFoundError(f"Missing data directory: {data_dir}")

    for data_source in data_dir.glob("*.json"):
        static_data_target = static_dir / data_source.name
        static_data_target.write_text(data_source.read_text(encoding="utf-8"), encoding="utf-8")

    url = f"http://{HOST}:{port}"
    timer = threading.Timer(1.0, lambda: webbrowser.open(url))
    timer.daemon = True
    timer.start()

    try:
        run_server(port)
    except KeyboardInterrupt:
        print("\nServer stopped.")


if __name__ == "__main__":
    main()
