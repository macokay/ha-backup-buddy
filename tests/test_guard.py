"""The guard between the friend and the file server."""

import socket
import socketserver
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

import pytest
import pytest_socket

sys.path.insert(0, str(Path(__file__).parents[1] / "backup_buddy"))

import quota_proxy  # noqa: E402


class Upstream(socketserver.ThreadingUnixStreamServer):
    """Stands in for rclone on its unix socket: answers 204, and remembers what it saw."""

    daemon_threads = True

    def __init__(self, path):
        super().__init__(path, UpstreamHandler)
        self.seen = []


class UpstreamHandler(socketserver.BaseRequestHandler):
    def handle(self):
        head, rest = quota_proxy.read_head(self.request)
        method, headers = quota_proxy.parse(head)
        body = len(rest)
        wanted = int(headers.get("content-length", "0"))
        chunked = "transfer-encoding" in headers
        tail = rest
        self.request.settimeout(2)
        try:
            while (chunked and not tail.endswith(b"0\r\n\r\n")) or (
                not chunked and body < wanted
            ):
                chunk = self.request.recv(65536)
                if not chunk:
                    break
                body += len(chunk)
                tail = (tail + chunk)[-8:]
        except OSError:
            pass
        if chunked and not tail.endswith(b"0\r\n\r\n"):
            return  # the upload never finished, so a real server would not answer either
        self.server.seen.append((method, headers.get("connection"), body))
        self.request.sendall(b"HTTP/1.1 204 No Content\r\nContent-Length: 0\r\n\r\n")


def ask(port, request, extra=b""):
    with socket.create_connection(("127.0.0.1", port), timeout=5) as sock:
        sock.sendall(request + extra)
        try:
            sock.shutdown(socket.SHUT_WR)
        except OSError:
            pass
        answer = b""
        try:
            while chunk := sock.recv(4096):
                answer += chunk
        except OSError:
            pass
        return answer


class GuardTest(unittest.TestCase):
    @pytest.fixture(autouse=True)
    def _sockets(self, socket_enabled):
        # The stand-in file server lives on a unix socket, like rclone does.
        pytest_socket.socket_allow_hosts(["127.0.0.1"], allow_unix_socket=True)
        yield

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory(dir="/tmp")
        self.path = f"{self.folder.name}/file-server.sock"
        self.upstream = Upstream(self.path)
        threading.Thread(target=self.upstream.serve_forever, daemon=True).start()
        self.room = 1000
        self.logs = []
        self.guard = quota_proxy.Guard(
            ("127.0.0.1", 0), self.path, lambda: self.room, self.logs.append
        )
        threading.Thread(target=self.guard.serve_forever, daemon=True).start()
        self.port = self.guard.server_address[1]

    def tearDown(self):
        for server in (self.guard, self.upstream):
            server.shutdown()
            server.server_close()
        self.folder.cleanup()

    def put(self, length, body=b""):
        return ask(
            self.port,
            f"PUT /a.tar HTTP/1.1\r\nHost: x\r\nContent-Length: {length}\r\n\r\n".encode(),
            body,
        )

    def test_a_write_that_fits_goes_through(self):
        self.assertIn(b"204", self.put(5, b"hello"))
        self.assertEqual(self.upstream.seen, [("PUT", "close", 5)])

    def test_a_write_that_does_not_fit_is_refused_before_it_starts(self):
        self.assertIn(b"507", self.put(5000))
        self.assertEqual(self.upstream.seen, [])
        self.assertEqual(len(self.logs), 1)
        self.assertIn("not enough room", self.logs[0])
        self.assertNotIn("a.tar", self.logs[0])

    def test_nothing_is_written_when_full_but_reading_and_deleting_still_work(self):
        self.room = 0
        self.assertIn(b"507", self.put(1, b"x"))
        for method in ("DELETE", "GET", "PROPFIND"):
            self.assertIn(
                b"204",
                ask(self.port, f"{method} /a.tar HTTP/1.1\r\nHost: x\r\n\r\n".encode()),
                method,
            )
        self.assertEqual(
            [seen[0] for seen in self.upstream.seen], ["DELETE", "GET", "PROPFIND"]
        )

    def test_every_request_is_checked_because_the_connection_is_closed_after_one(self):
        request = b"GET /a HTTP/1.1\r\nHost: x\r\nConnection: keep-alive\r\n\r\n"
        ask(self.port, request)
        self.assertEqual(self.upstream.seen, [("GET", "close", 0)])

    def test_an_upload_without_a_length_is_cut_off_when_it_runs_over(self):
        self.room = 100
        request = (
            b"PUT /a.tar HTTP/1.1\r\nHost: x\r\nTransfer-Encoding: chunked\r\n\r\n"
        )
        answer = ask(self.port, request, b"200\r\n" + b"x" * 512 + b"\r\n0\r\n\r\n")
        self.assertNotIn(b"204", answer)
        self.assertEqual(self.upstream.seen, [])

    def test_the_file_server_is_not_on_a_tcp_port(self):
        self.assertIsInstance(self.guard.upstream, str)
        self.assertEqual(self.upstream.address_family, socket.AF_UNIX)

    def test_an_upload_that_runs_over_in_the_middle_is_cut_off(self):
        self.room = 100
        with socket.create_connection(("127.0.0.1", self.port), timeout=5) as sock:
            sock.sendall(
                b"PUT /a.tar HTTP/1.1\r\nHost: x\r\nTransfer-Encoding: chunked\r\n\r\n"
            )
            sock.sendall(b"3c\r\n" + b"x" * 60 + b"\r\n")
            time.sleep(0.3)
            sock.sendall(b"3c\r\n" + b"x" * 60 + b"\r\n")
            sock.settimeout(5)
            answer = b""
            try:
                while chunk := sock.recv(4096):
                    answer += chunk
            except OSError:
                pass
        self.assertNotIn(b"204", answer)
        time.sleep(0.3)
        self.assertTrue(any("Cut off" in line for line in self.logs))

    def test_uploads_that_are_together_too_big_are_cut_off_when_the_disk_fills(self):
        # Each upload had room when it started. Another upload then fills the disk.
        self.guard.recheck_bytes = 50
        with socket.create_connection(("127.0.0.1", self.port), timeout=5) as sock:
            sock.sendall(
                b"PUT /a.tar HTTP/1.1\r\nHost: x\r\nTransfer-Encoding: chunked\r\n\r\n"
            )
            sock.sendall(b"3c\r\n" + b"x" * 60 + b"\r\n")
            time.sleep(0.3)
            self.room = 0
            sock.sendall(b"3c\r\n" + b"x" * 60 + b"\r\n")
            sock.settimeout(5)
            answer = b""
            try:
                while chunk := sock.recv(4096):
                    answer += chunk
            except OSError:
                pass
        self.assertNotIn(b"204", answer)
        time.sleep(0.3)
        self.assertTrue(any("Cut off" in line for line in self.logs))

    def test_a_chunked_upload_that_fits_goes_through(self):
        request = (
            b"PUT /a.tar HTTP/1.1\r\nHost: x\r\nTransfer-Encoding: chunked\r\n\r\n"
        )
        self.assertIn(b"204", ask(self.port, request, b"5\r\nhello\r\n0\r\n\r\n"))

    def test_garbage_is_ignored(self):
        self.assertEqual(ask(self.port, b"\x00" * 20000), b"")


if __name__ == "__main__":
    unittest.main()
