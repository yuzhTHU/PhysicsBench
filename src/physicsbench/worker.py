"""Inside bubblewrap: bridge the local CLI to its inference-only Unix socket."""
import errno
import os
import selectors
import socket
import socketserver
import subprocess
import sys
import threading


class Bridge(socketserver.BaseRequestHandler):
    def handle(self):
        with socket.socket(socket.AF_UNIX) as upstream, selectors.DefaultSelector() as sel:
            upstream.connect("/route.sock")
            sel.register(self.request, selectors.EVENT_READ, upstream)
            sel.register(upstream, selectors.EVENT_READ, self.request)
            while sel.get_map():
                for key, _ in sel.select():
                    data = key.fileobj.recv(65536)
                    if data:
                        key.data.sendall(data)
                    else:
                        sel.unregister(key.fileobj)
                        try:
                            key.data.shutdown(socket.SHUT_WR)
                        except OSError as error:
                            if error.errno != errno.ENOTCONN:
                                raise


if __name__ == "__main__":
    os.makedirs("/home/agent", exist_ok=True)
    with socketserver.ThreadingTCPServer(("127.0.0.1", 18761), Bridge) as server:
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, daemon=True).start()
        sys.exit(subprocess.call(sys.argv[1:]))
