"""HTTP authorization boundary for BIZ director access and shared simulation time."""
from urllib.parse import urlsplit

from database import accounts
import simulation_clock
from local_domains import LOCAL_HOSTS, hostname, enabled as local_domains_enabled


class SiteScopeError(PermissionError):
    """A website cannot authenticate for a different company."""


def authorization(handler):
    return getattr(handler, "headers", {}).get("Authorization", "")


def site_company(handler):
    return LOCAL_HOSTS.get(hostname(getattr(handler, 'headers', {}).get('Host',''))) if local_domains_enabled() else None


def enforce_site(handler):
    """A company host may never serve another company's authenticated work."""
    company = site_company(handler)
    if not company:
        return False
    parts = urlsplit(handler.path).path.strip('/').split('/')
    api_company = parts[2] if len(parts)>=3 and parts[:2]==['api','companies'] and parts[2] in server.COMPANY_NAMES else None
    workspace_company = parts[1] if len(parts)==3 and parts[0]=='companies' and parts[2]=='workspace' else 'biz' if parts[:2]==['biz','floors'] or parts[:2]==['biz','direktur'] else None
    if (workspace_company and workspace_company != company) or (api_company and api_company != company):
        handler.send_data({'error':'Ruang kerja ini bukan milik perusahaan pada domain ini.'}, status=403)
        return True
    if authorization(handler):
        with server.connect() as db:
            user = accounts.principal(db, authorization(handler))
        if user and user.get('company_slug') != company:
            handler.send_data({'error':'Sesi berasal dari perusahaan lain. Masuk menggunakan akun perusahaan pada website ini.'}, status=403)
            return True
    return False


def identity(db, handler, *, role=None, company=None):
    user = accounts.principal(db, authorization(handler))
    if not user:
        raise PermissionError("Silakan login terlebih dahulu.")
    if user.get("must_change_password"):
        raise PermissionError("Ganti password awal sebelum membuka data atau menjalankan aksi.")
    if role and user["role"] != role:
        raise PermissionError("Peran akun tidak memiliki akses ini.")
    if company and (company == "biz" or user["role"] != "company_admin" or user["company_slug"] != company):
        raise PermissionError("Akun hanya dapat mengakses perusahaan sendiri.")
    return user


def simulator(db, handler):
    return identity(db, handler, role="simulator_admin")


def company_authorized(db, handler, slug):
    try:
        identity(db, handler, company=slug)
        return True
    except PermissionError:
        return False


def world_view(db, handler, world):
    from web_views import visual_world
    result = visual_world(world)
    result["simulation"] = simulation_clock.public_state(db)
    return result


def _json(handler):
    if handler.headers.get("Content-Type", "").split(";")[0] != "application/json":
        raise ValueError("Gunakan data JSON.")
    body = handler.read_json_body("Data permintaan tidak valid.")
    if not isinstance(body, dict):
        raise ValueError("Data permintaan harus berupa objek.")
    return body


def _company_workspace(db, handler, slug):
    from database import operations
    identity(db,handler,company=slug)
    world=server.load_world(db)
    name=server.COMPANY_NAMES[slug]
    from product_catalogue import catalogue
    body=dict(floor='company',company=slug,name=name,day=world['day'],tick=world['tick'],
              online=server.online(world,name),supplier=world['suppliers'].get(name),
              rounds=operations.logs(db,name),schedule=operations.schedules(db,name),
              catalogue=catalogue(world['products'], name))
    return body


def _floor_workspace(db, handler, floor):
    from database import floors
    identity(db, handler)
    if floor not in floors.ACCOUNTS:
        raise LookupError('Lantai tidak ditemukan.')
    floor_identity(db,handler,floor)
    body = floors.workspace(db,server.load_world(db),floor)
    return body


def _login(db, handler, payload):
    requested = payload.get('company_slug')
    if requested is not None and (not isinstance(requested,str) or requested not in server.COMPANY_NAMES):
        raise ValueError('Perusahaan login tidak valid.')
    bound = site_company(handler)
    if bound and requested and requested != bound:
        raise SiteScopeError('Perusahaan login tidak sesuai dengan domain website.')
    floor = payload.get('floor_slug')
    if floor is not None:
        from database.floors import ACCOUNTS
        if not isinstance(floor,str) or floor not in ACCOUNTS or (bound or requested) != 'biz':
            raise ValueError('Lantai login tidak valid.')
    status, body = accounts.authenticate(db, payload.get("username"), payload.get("password"), company=bound or requested, floor=floor)
    return status, body


def _dispatch(db, handler, path, parts, method, payload, *, floor_route, company_route):
    if company_route and method == 'GET':
        return 200, _company_workspace(db, handler, parts[2])
    if floor_route and method == 'GET':
        return 200, _floor_workspace(db, handler, parts[4])
    if path == '/api/auth/login' and method == 'POST':
        return _login(db, handler, payload)
    if path == '/api/auth/password' and method == 'POST':
        return accounts.change_password(db, authorization(handler), payload.get('current_password'), payload.get('new_password'))
    if path == '/api/auth/logout' and method == 'POST':
        accounts.logout(db, authorization(handler))
        return 200, {'logged_out': True}
    if path == '/api/auth/me' and method == 'GET':
        user = accounts.principal(db, authorization(handler))
        if not user:
            raise PermissionError("Silakan login terlebih dahulu.")
        return 200, {'user': user}
    if path == '/api/simulation' and method == 'GET':
        return 200, simulation_clock.public_state(db)
    if path == '/api/simulation/control' and method == 'POST':
        simulator(db, handler)
        if not payload or set(payload) - {'running', 'interval_ms'}:
            raise ValueError("Kontrol waktu tidak valid.")
        return 200, simulation_clock.configure(db, **payload)
    raise LookupError("Halaman tidak tersedia.")


def _route(handler, method):
    path = urlsplit(handler.path).path.rstrip("/")
    parts = path.strip("/").split("/")
    floor_route = len(parts)==5 and parts[:4]==['api','companies','biz','floors']
    company_route = len(parts)==4 and parts[:2]==['api','companies'] and parts[2] in server.COMPANY_NAMES and parts[2]!='biz' and parts[3]=='workspace'
    known = floor_route or company_route or path.startswith('/api/auth/') or path in {'/api/simulation', '/api/simulation/control'}
    if not known:
        return False
    expected = {'/api/auth/login':'POST','/api/auth/password':'POST','/api/auth/logout':'POST',
                '/api/auth/me':'GET','/api/simulation':'GET','/api/simulation/control':'POST'}
    if (path in expected and method != expected[path]) or ((floor_route or company_route) and method != 'GET'):
        handler.send_data({'error':'Metode permintaan tidak tersedia.'},status=405)
        return True
    try:
        payload = _json(handler) if method == 'POST' else None
        with server.connect() as db, db:
            db.execute("BEGIN IMMEDIATE" if method == "POST" else "BEGIN")
            status, body = _dispatch(
                db, handler, path, parts, method, payload,
                floor_route=floor_route, company_route=company_route,
            )
        handler.send_data(body, status=status)
    except PermissionError as error:
        handler.send_data({"error": str(error)}, status=403 if authorization(handler) or isinstance(error,SiteScopeError) else 401)
    except LookupError as error:
        handler.send_data({"error": str(error)}, status=404)
    except (ValueError, TypeError) as error:
        handler.send_data({"error": str(error)}, status=400)
    return True


def get(handler):
    return _route(handler, "GET")


def post(handler):
    return _route(handler, "POST")

def director(db, handler):
    return floor_identity(db, handler, "director")

def floor_identity(db, handler, floor):
    user = identity(db,handler)
    role = 'biz_director' if floor == 'director' else 'company_admin'
    if user['company_slug'] != 'biz' or user.get('floor_slug') != floor or user['role'] != role:
        raise PermissionError('Akun hanya dapat membuka lantai miliknya.')
    return user
