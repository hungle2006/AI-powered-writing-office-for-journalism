"""Socket and failure semantics of the reusable Worker transport."""
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread, Lock
import json
import socket
import unittest

from worker_transport import WorkerConnectionPool, WorkerUnavailable


ORIGIN = "https://example.office.workers.dev"


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        with self.server.record_lock:
            self.server.records.append((self.path, self.client_address[1], body))
        if body == b"drop":
            self.close_connection = True
            self.connection.shutdown(socket.SHUT_RDWR)
            return
        if body == b"truncated":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", "40")
            self.end_headers()
            self.wfile.write(b"{}")
            self.wfile.flush()
            self.close_connection = True
            return
        status = 307 if body == b"redirect" else 403 if body == b"denied" else 200
        output=json.dumps({"body":body.decode()}).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        if status==307:
            self.send_header("Location", "https://not-the-worker.invalid/internal")
        self.send_header("Content-Length", str(len(output)))
        self.end_headers()
        self.wfile.write(output)


class WorkerTransportTests(unittest.TestCase):
    def setUp(self):
        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.http.records = []
        self.http.record_lock = Lock()
        self.http.daemon_threads = True
        self.thread = Thread(target=self.http.serve_forever, kwargs={"poll_interval": .01}, daemon=True)
        self.thread.start()
        self.t = 1
        self.connections = []
        def factory(host, timeout):
            c = HTTPConnection("127.0.0.1", self.http.server_port, timeout=timeout)
            self.connections.append(c)
            return c
        self.pool = WorkerConnectionPool(factory=factory, clock=lambda:self.t, max_idle=2)

    def tearDown(self):
        for conn in self.connections:
            conn.close()
        self.http.shutdown()
        self.http.server_close()
        self.thread.join()

    def post(self, body, origin=ORIGIN):
        return self.pool.post(origin,body,{"Content-Type":"application/json","Authorization":"Bearer fixture"})

    def test_reuses_actual_http11_socket_only_for_same_origin_after_complete_response(self):
        for x in (b"first",b"second"):
            r=self.post(x)
            self.assertEqual((r.status,r.content_type,json.loads(r.body)),(200,"application/json",{"body":x.decode()}))
        self.assertEqual(len(self.connections),1)
        self.assertEqual(len({port for _,port,_ in self.http.records}),1)
        self.assertEqual([path for path,_,_ in self.http.records],["/internal","/internal"])
        self.post(b"scope", "https://different.office.workers.dev")
        self.assertEqual(len(self.connections),2)
        self.t+=9
        self.post(b"expired")
        self.assertEqual(len(self.connections),3)
        self.assertTrue(all(c.sock is None for c in self.connections[:2]))

    def test_network_failure_or_partial_read_is_not_replayed(self):
        self.post(b"prime")
        for body in (b"drop",b"truncated"):
            with self.assertRaises(WorkerUnavailable):
                self.post(body)
            self.assertEqual(sum(b==body for _,_,b in self.http.records),1)
        self.assertEqual(self.post(b"later").status,200)

    def test_no_redirect_no_broad_target(self):
        self.assertEqual(self.post(b"redirect").status,307)
        self.assertEqual(self.post(b"denied").status,403)
        with self.assertRaises(WorkerUnavailable):
            self.post(b"blocked","https://example.office.workers.dev/path")
        self.assertEqual([b for _,_,b in self.http.records],[b"redirect",b"denied"])

    def test_concurrent_leases_preserve_all_bodies_once_and_bound_idle_sockets(self):
        packets=[str(i).encode() for i in range(12)]
        with ThreadPoolExecutor(max_workers=4) as executor:
            replies=list(executor.map(self.post,packets))
        self.assertEqual([json.loads(r.body)["body"] for r in replies],[b.decode() for b in packets])
        self.assertCountEqual([b for _,_,b in self.http.records],packets)
        self.assertLessEqual(sum(c.sock is not None for c in self.connections),2)


if __name__ == "__main__":
    unittest.main()
