import pytest
from app import auth
from conftest import PASSWORD


def test_setup_needs_the_code_and_works_once(client, new_client):
    assert client.get("/api/auth/status").json()["setup_needed"]
    wrong = client.post("/api/auth/setup", json={"code": "nope", "password": PASSWORD})
    assert wrong.status_code == 403
    body = {"code": auth.setup_code, "password": PASSWORD}
    assert client.post("/api/auth/setup", json=body).status_code == 200
    assert client.get("/api/auth/status").json()["admin"]
    assert new_client().post("/api/auth/setup", json=body).status_code == 409


def test_login_and_logout(admin_client, client):
    assert client.post("/api/auth/login", json={"username": "admin", "password": "wrong"}).status_code == 403
    assert client.post("/api/auth/login", json={"username": "root", "password": PASSWORD}).status_code == 403
    assert client.post("/api/auth/login", json={"username": "Admin", "password": PASSWORD}).status_code == 200
    assert client.get("/api/admin/overview").status_code == 200
    client.post("/api/auth/logout")
    assert client.get("/api/admin/overview").status_code == 401


def test_repeated_failures_are_locked_out(admin_client, client):
    for _ in range(auth.MAX_FAILURES):
        client.post("/api/auth/login", json={"username": "admin", "password": "wrong"})
    assert client.post("/api/auth/login", json={"username": "admin", "password": PASSWORD}).status_code == 429


def test_session_cookie_flags(client):
    response = client.post("/api/auth/setup", json={"code": auth.setup_code, "password": PASSWORD})
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie


def test_changing_the_password_signs_out_other_sessions(admin_client, client):
    client.post("/api/auth/login", json={"username": "admin", "password": PASSWORD})
    body = {"current": PASSWORD, "password": "another long one"}
    assert admin_client.post("/api/admin/password", json=body).status_code == 200
    assert admin_client.get("/api/admin/overview").status_code == 200
    assert client.get("/api/admin/overview").status_code == 401


def test_reset_admin(admin_client):
    auth.reset_admin()
    assert admin_client.get("/api/auth/status").json() == {
        "setup_needed": True, "admin": False, "profile_id": None, "min_password": auth.MIN_PASSWORD}


@pytest.mark.parametrize("method,path", [
    ("GET", "/api/admin/overview"), ("DELETE", "/api/admin/profiles/1"), ("PATCH", "/api/admin/profiles/1"),
    ("POST", "/api/admin/backup"), ("POST", "/api/admin/preview"), ("POST", "/api/admin/settings"),
    ("GET", "/api/admin/lessons"), ("GET", "/api/admin/lessons/u0-l1"), ("PUT", "/api/admin/lessons/u0-l1"),
    ("DELETE", "/api/admin/lessons/u0-l1"), ("GET", "/api/admin/card/1/u0-l1/c1"),
])
def test_admin_routes_need_the_admin(client, learner, method, path):
    pid = learner(pin="1234")
    client.post(f"/api/auth/profile/{pid}", json={"pin": "1234"})
    assert client.request(method, path, json={}).status_code == 401


def test_pin_protects_a_profile(client, learner, admin_client):
    pid = learner(pin="1234")
    other = learner("Grace", pin="5678")
    assert client.get(f"/api/p/{pid}/summary").status_code == 401
    assert client.post(f"/api/auth/profile/{pid}", json={"pin": "0000"}).status_code == 403
    assert client.post(f"/api/auth/profile/{pid}", json={"pin": "1234"}).status_code == 200
    assert client.get(f"/api/p/{pid}/summary").status_code == 200
    assert client.get(f"/api/p/{other}/summary").status_code == 401
    assert admin_client.get(f"/api/p/{pid}/summary").status_code == 200


@pytest.mark.parametrize("spelling", ["+{}", "{}.0", "%20{}", "{}%20", "0_{}", "%EF%BC%91"])
def test_pin_check_cant_be_bypassed_by_id_spelling(client, learner, spelling):
    pid = learner(pin="1234")
    assert pid == 1
    assert client.get(f"/api/p/{spelling.format(pid)}/summary").status_code == 401


def test_secrets_are_never_returned(client, learner):
    pid = learner(pin="1234")
    learner("Grace")
    profiles = client.get("/api/profiles").json()
    assert [p["has_pin"] for p in profiles] == [True, False]
    client.post(f"/api/auth/profile/{pid}", json={"pin": "1234"})
    assert "scrypt" not in client.get("/api/profiles").text + client.get(f"/api/p/{pid}/summary").text


def test_signup_can_be_closed(client, admin_client):
    admin_client.post("/api/admin/settings", json={"open_signup": False})
    body = {"name": "Ada", "avatar": "🌀", "color": "#4f8cff"}
    assert client.post("/api/profiles", json=body).status_code == 403
    assert admin_client.post("/api/profiles", json=body).status_code == 200
