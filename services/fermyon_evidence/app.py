"""Private Fermyon adapter; no outbound access, logs, model calls or persistence."""
import hmac
import hashlib
from urllib.parse import urlsplit
from spin_sdk.http import IncomingHandler, Request, Response
from auth_digest import RANKING_KEY_SHA256
from rank_contract import rank_payload


def response(status, body):
    return Response(status, {'content-type': 'application/json', 'cache-control': 'no-store'}, body)


class IncomingHandler(IncomingHandler):
    def handle_request(self, request: Request) -> Response:
        path = urlsplit(request.uri).path
        if request.method == 'GET' and path == '/health':
            return response(200, b'{"service":"office-evidence-ranking","ready":true}')
        if request.method != 'POST' or path != '/rank':
            return response(404, b'{"error":"not_found"}')
        supplied = request.headers.get('authorization', '')
        if not isinstance(supplied, str) or not supplied.startswith('Bearer ') or len(supplied) > 160:
            return response(401, b'{"error":"unauthorized"}')
        presented = hashlib.sha256(supplied[7:].encode('utf-8')).hexdigest()
        if not hmac.compare_digest(presented, RANKING_KEY_SHA256):
            return response(401, b'{"error":"unauthorized"}')
        try:
            return response(200, rank_payload(request.body))
        except (ValueError, TypeError, ArithmeticError, RecursionError, UnicodeError):
            return response(400, b'{"error":"invalid_request"}')
