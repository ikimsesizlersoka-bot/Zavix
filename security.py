"""ZAVIX hardening layer for the existing single-worker Render service."""
from legal import app
from flask import request, jsonify, Response
from collections import deque
import threading
import time

# Do not trust arbitrary client-supplied forwarding/IP headers.
# Global limits are per worker and restart with the service.
_lock = threading.Lock()
_admin_requests = deque()
_home_requests = deque()


def allow(bucket, limit, seconds=60):
    now = time.monotonic()
    with _lock:
        while bucket and bucket[0] <= now - seconds:
            bucket.popleft()
        if len(bucket) >= limit:
            return False
        bucket.append(now)
        return True



@app.before_request
def security_gate():
    if request.path == '/admin' and request.method in ('GET', 'HEAD'):
        # Limit all credential-bearing requests, including correct credentials.
        # This is a shared budget, so a busy service can briefly delay the owner.
        if request.headers.get('Authorization') and not allow(_admin_requests, 10):
            return Response('Çok fazla yönetim paneli isteği. Bir dakika sonra tekrar deneyin.',
                            status=429, headers={'Retry-After':'60'}, mimetype='text/plain')
    if request.path == '/' and request.method == 'GET':
        if not allow(_home_requests, 120):
            return Response('Sunucu yoğun. Bir dakika sonra tekrar deneyin. / Server busy.',
                            status=429, headers={'Retry-After':'60'}, mimetype='text/plain')
    if request.path in ('/download', '/preview') and request.method == 'POST':
        # Reject explicit cross-origin browser requests. CLI bots still require rate limits.
        if request.headers.get('Sec-Fetch-Site') == 'cross-site':
            return jsonify(error='İstek reddedildi. / Request rejected.'), 403
        origin = request.headers.get('Origin')
        expected = 'https://dkvideo.onrender.com' if request.host.split(':')[0].lower() == 'dkvideo.onrender.com' else 'https://zavix.onrender.com'
        if origin and origin != expected:
            return jsonify(error='İstek reddedildi. / Request rejected.'), 403
        if not request.is_json:
            return jsonify(error='Geçersiz istek. / Invalid request.'), 415


@app.after_request
def security_headers(response):
    response.headers.setdefault('X-Content-Type-Options', 'nosniff')
    response.headers.setdefault('X-Frame-Options', 'DENY')
    response.headers.setdefault('Referrer-Policy', 'no-referrer')
    response.headers.setdefault('Permissions-Policy', 'camera=(), microphone=(), geolocation=()')
    response.headers.setdefault('Strict-Transport-Security', 'max-age=86400')
    if request.path == '/admin':
        response.headers['Cache-Control'] = 'no-store, private'
        response.headers['X-Robots-Tag'] = 'noindex, nofollow'
    if request.path in ('/download', '/preview') or request.path.startswith('/download-progress/'):
        response.headers['Cache-Control'] = 'no-store, private'
    # Preserve existing CSP on legal/admin pages. Main page uses inline JS and
    # external thumbnails; do not add an untested policy that breaks downloads.
    return response
