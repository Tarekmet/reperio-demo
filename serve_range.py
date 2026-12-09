#!/usr/bin/env python3
"""Static file server with HTTP Range (206) support, bound to localhost only. Stdlib only.

    python3 serve_range.py [directory] [port]        default: current directory, 8001

Python's built-in `http.server` ignores Range headers and sends the whole file with 200.
PMTiles (the map's tile archive) reads the file in byte ranges, so it needs 206 responses.
"""
import http.server, os, re, sys

class RangeHandler(http.server.SimpleHTTPRequestHandler):
    def send_head(self):
        rng = self.headers.get("Range")
        path = self.translate_path(self.path)
        if not rng or not os.path.isfile(path):
            return super().send_head()
        m = re.match(r"bytes=(\d*)-(\d*)$", rng.strip())
        size = os.path.getsize(path)
        if not m or (m.group(1) == "" and m.group(2) == ""):
            return super().send_head()
        if m.group(1) == "":                     # suffix range: last N bytes
            start, end = max(0, size - int(m.group(2))), size - 1
        else:
            start = int(m.group(1))
            end = int(m.group(2)) if m.group(2) else size - 1
        if start >= size or start > end:
            self.send_response(416); self.send_header("Content-Range", f"bytes */{size}"); self.end_headers(); return None
        end = min(end, size - 1)
        f = open(path, "rb"); f.seek(start)
        self._remaining = end - start + 1
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(self._remaining))
        self.end_headers()
        return f

    def copyfile(self, source, outputfile):
        n = getattr(self, "_remaining", None)
        self._remaining = None
        try:
            if n is None:
                return super().copyfile(source, outputfile)
            while n > 0:
                chunk = source.read(min(65536, n))
                if not chunk:
                    break
                outputfile.write(chunk); n -= len(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass                                   # the browser closed the connection: normal, not an error

    def end_headers(self):
        self.send_header("Accept-Ranges", "bytes") if not self._headers_buffer_has("Accept-Ranges") else None
        super().end_headers()

    def _headers_buffer_has(self, name):
        return any(name.lower().encode() in h.lower() for h in getattr(self, "_headers_buffer", []))

    def handle(self):
        try:
            super().handle()
        except (BrokenPipeError, ConnectionResetError):
            pass

if __name__ == "__main__":
    d = sys.argv[1] if len(sys.argv) > 1 else "."
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 8001
    os.chdir(d)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), RangeHandler)
    print(f"Serving {os.getcwd()} on http://127.0.0.1:{port}/ (Range requests supported). Ctrl-C to stop.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
