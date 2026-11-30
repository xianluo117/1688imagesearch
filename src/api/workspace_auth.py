"""Server-side sign-in for the browser workspace, separate from API-key clients."""
from collections import OrderedDict
from hashlib import sha256
from hmac import compare_digest
from html import escape
from secrets import token_urlsafe
from time import monotonic
from urllib.parse import parse_qs, urlencode

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from starlette.middleware.base import BaseHTTPMiddleware

_PAGES = frozenset({'/queue', '/console', '/setting', '/keys'})
_COOKIE = 'workspace_session'
_TTL = 8 * 60 * 60
_NO_STORE = {'Cache-Control': 'no-store'}
router = APIRouter(include_in_schema=False)


class WorkspaceSessions:
    def __init__(self):
        self._tokens: OrderedDict[bytes, float] = OrderedDict()

    def active(self, token: str | None) -> bool:
        if not token or len(token) != 43:
            return False
        digest = sha256(token.encode()).digest()
        if self._tokens.get(digest, 0) > monotonic():
            return True
        self._tokens.pop(digest, None)
        return False

    def revoke(self, token: str | None) -> None:
        if token and len(token) == 43:
            self._tokens.pop(sha256(token.encode()).digest(), None)

    def issue(self) -> str:
        now = monotonic()
        while self._tokens and (next(iter(self._tokens.values())) <= now or len(self._tokens) >= 1024):
            self._tokens.popitem(last=False)
        token = token_urlsafe(32)
        self._tokens[sha256(token.encode()).digest()] = now + _TTL
        return token


def signed_in(request: Request) -> bool:
    return request.app.state.workspace_sessions.active(request.cookies.get(_COOKIE))


def _same_origin(request: Request, *, require_origin: bool) -> bool:
    site = request.headers.get('sec-fetch-site')
    if site and site != 'same-origin':
        return False
    origin = request.headers.get('origin')
    if origin is None:
        return not require_origin
    return origin == f'{request.url.scheme}://{request.url.netloc}'


def workspace_api_session(request: Request) -> bool:
    return (
        request.headers.get('x-workspace-request') == '1'
        and _same_origin(request, require_origin=request.method not in {'GET', 'HEAD'})
        and signed_in(request)
    )


def _destination(value: str) -> str:
    return value if value in _PAGES else '/queue'


def _redirect(target: str) -> RedirectResponse:
    return RedirectResponse(target, status_code=303, headers=_NO_STORE)


class WorkspacePageGate(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path.rstrip('/') or '/'
        if request.method in {'GET', 'HEAD'} and (path in _PAGES or path == '/'):
            if not signed_in(request):
                return _redirect('/login?' + urlencode({'next': _destination(path)}))
            response = await call_next(request)
            response.headers.update(_NO_STORE)
            return response
        return await call_next(request)


def _login_page(destination: str, error: str = '', status: int = 200) -> HTMLResponse:
    message = f'<p class="error" role="alert">{escape(error)}</p>' if error else ''
    action = escape('/login?' + urlencode({'next': destination}), quote=True)
    return HTMLResponse(f'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>登录 · 1688 工作台</title>
<style>
* {{box-sizing:border-box}} body {{margin:0;min-height:100vh;display:grid;place-items:center;padding:20px;background:#f5f7fb;color:#0f172a;font:15px system-ui,sans-serif}}
main {{width:min(100%,410px);padding:32px;background:#fff;border:1px solid #e2e8f0;border-radius:16px}}
.brand {{margin:0 0 20px;color:#1d4ed8;font-size:13px;font-weight:700;letter-spacing:.09em}}
h1 {{margin:0;font-size:26px}} p {{color:#475569;line-height:1.55}} label {{display:block;margin:24px 0 8px;font-weight:600}}
input,button {{width:100%;padding:11px 12px;border-radius:8px;font:inherit}} input {{border:1px solid #94a3b8}}
button {{margin-top:16px;border:0;background:#1d4ed8;color:white;font-weight:700;cursor:pointer}}
:focus-visible {{outline:3px solid #60a5fa;outline-offset:2px}} .error {{color:#b91c1c;margin:12px 0 0}}
</style></head><body><main>
<p class="brand">1688 WORKSPACE</p><h1>登录工作台</h1>
<p>输入访问密码后进入管理页面。密码为现有的 SEARCH_API_KEY。</p>
<form action="{action}" method="post">
<label for="workspace-password">访问密码</label>
<input id="workspace-password" name="password" type="password" autocomplete="current-password" required maxlength="1024" autofocus>
{message}<button type="submit">登录</button></form></main></body></html>''', status_code=status,
        headers={**_NO_STORE, 'Content-Security-Policy': "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"},
    )


@router.get('/login', response_class=HTMLResponse)
async def login_page(request: Request, next: str = '/queue'):
    destination = _destination(next)
    return _redirect(destination) if signed_in(request) else _login_page(destination)


@router.post('/login')
async def login(request: Request, next: str = '/queue'):
    destination = _destination(next)
    if not _same_origin(request, require_origin=True):
        return _login_page(destination, '请从本站登录页面提交。', 403)
    if request.headers.get('content-type', '').split(';', 1)[0] != 'application/x-www-form-urlencoded':
        return _login_page(destination, '请求格式无效。', 400)
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 16384:
            return _login_page(destination, '请求过长。', 413)
        body.extend(chunk)
    try:
        fields = parse_qs(body.decode('utf-8'), keep_blank_values=True, max_num_fields=4)
        password = fields.get('password', [''])[0].strip()
    except ValueError:
        return _login_page(destination, '请求格式无效。', 400)
    expected = request.app.state.settings.search_api_key
    if not password or not compare_digest(password.encode(), expected.encode()):
        return _login_page(destination, '访问密码不正确，请重试。', 401)
    sessions = request.app.state.workspace_sessions
    sessions.revoke(request.cookies.get(_COOKIE))
    response = _redirect(destination)
    response.set_cookie(_COOKIE, sessions.issue(), httponly=True, secure=request.url.scheme == 'https', samesite='strict')
    return response


@router.post('/logout')
async def logout(request: Request):
    if not _same_origin(request, require_origin=True):
        return HTMLResponse('请求来源无效。', status_code=403, headers=_NO_STORE)
    request.app.state.workspace_sessions.revoke(request.cookies.get(_COOKIE))
    response = _redirect('/login')
    response.delete_cookie(_COOKIE, httponly=True, secure=request.url.scheme == 'https', samesite='strict')
    return response
