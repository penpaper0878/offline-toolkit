"""Single sign-on with an OpenID Connect provider (IDN-013): the owner's settings, a sign-in from start to session, the account
found by the provider's subject or the email or made, every way the provider's answer is refused, the second factor still asked,
and the ticket good once and for nothing else. The provider is tests/fake_oidc.py, answering in place of the network."""

import urllib.parse

import pytest

from app.core import totp
from app.modules.identity import twofactor
from tests.conftest import PASSWORD, login, register
from tests.fake_oidc import CLIENT_ID, ISSUER, SECRET, FakeProvider

API = "/api/v1"
ENGINEER = "engineer@sahyadri.example"


@pytest.fixture()
def idp(monkeypatch):
    return FakeProvider(monkeypatch)


def _settings(**kw):
    out = {"enabled": True, "provider_name": "Sahyadri directory", "issuer": ISSUER, "client_id": CLIENT_ID, "client_secret": SECRET,
           "domains": ["sahyadri.example"], "create_accounts": False, "default_role": "viewer"}
    out.update(kw)
    return out


def _turn_on(client, owner, **kw):
    r = client.put(f"{API}/organization/sso", headers=owner, json=_settings(**kw))
    assert r.status_code == 200, r.text
    return r.json()


def _through(client, idp, email, sub="sub-engineer", typed=None, **claims):
    """Start, sign in at the provider, come back: the Location the callback sends the browser to."""
    r = client.post(f"{API}/auth/sso/start", json={"email": typed or email or ENGINEER})
    assert r.status_code == 200, r.text
    back = idp.authorize(r.json()["url"], sub, email, **claims)
    r = client.get(f"{API}/auth/sso/callback", params=back, follow_redirects=False)
    assert r.status_code == 303, r.text
    return r.headers["location"]


def _ticket(location):
    assert location.startswith("http://testserver/sso#ticket="), location
    return location.split("#ticket=", 1)[1]


def _error(location):
    assert location.startswith("http://testserver/login#sso_error="), location
    return location.split("#sso_error=", 1)[1]


def _finish(client, location):
    return client.post(f"{API}/auth/sso/finish", json={"ticket": _ticket(location)})


def _bearer(r):
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_the_owner_sets_it_and_the_secret_never_comes_back(client, team, idp):
    owner = team["owner"]
    blank = client.get(f"{API}/organization/sso", headers=owner).json()
    assert blank["enabled"] is False and blank["redirect_uri"] == "http://testserver/api/v1/auth/sso/callback" and blank["client_secret_set"] is False
    assert client.get(f"{API}/auth/options").json()["single_sign_on"] is False
    for role in ("admin", "engineer"):
        assert client.get(f"{API}/organization/sso", headers=team[role]).status_code == 403
        assert client.put(f"{API}/organization/sso", headers=team[role], json=_settings()).status_code == 403
    saved = _turn_on(client, owner, domains=[" Sahyadri.example ", "@sahyadri-design.example", "sahyadri.example"])
    assert saved["domains"] == ["sahyadri.example", "sahyadri-design.example"] and saved["client_secret_set"] is True
    assert "client_secret" not in saved and SECRET not in str(client.get(f"{API}/organization/sso", headers=owner).json())
    assert client.get(f"{API}/auth/options").json()["single_sign_on"] is True
    # saved again without a secret: the one saved stays; an empty one clears it (a public client)
    body = _settings()
    del body["client_secret"]
    assert client.put(f"{API}/organization/sso", headers=owner, json=body).json()["client_secret_set"] is True
    assert client.put(f"{API}/organization/sso", headers=owner, json=_settings(client_secret="")).json()["client_secret_set"] is False
    audit = client.get(f"{API}/users/audit", headers=owner).json()
    said = [a["summary"] for a in audit if a["action"] == "organization.sso_updated"]
    assert said[-1] == "Single sign-on with Sahyadri directory turned on for sahyadri.example, sahyadri-design.example; no accounts made"
    assert not any(SECRET in a["summary"] for a in audit)
    test = client.post(f"{API}/organization/sso/test", headers=owner, json={"issuer": ISSUER}).json()
    assert test["token_endpoint"] == f"{ISSUER}/token" and test["signing_keys"] == 1 and test["pkce"] is True


def test_settings_are_checked(client, owner, idp):
    def problem(**kw):
        r = client.put(f"{API}/organization/sso", headers=owner, json=_settings(**kw))
        assert r.status_code == 422, r.text
        return r.json()["error"]["message"]

    assert "https://" in problem(issuer="http://idp.sahyadri.example")
    assert "no query" in problem(issuer=f"{ISSUER}?tenant=1")
    assert "client ID" in problem(client_id=" ")
    assert "at least one email domain" in problem(domains=[])
    assert "anyone can have an address there" in problem(domains=["gmail.com"])
    assert "Not an email domain: sahyadri" in problem(domains=["sahyadri"])
    assert "does not make owners" in problem(default_role="owner")
    assert "Choose a role" in problem(default_role="11111111-1111-1111-1111-111111111111")
    idp.down = True
    assert "could not be read, so single sign-on stays off" in problem()
    assert client.put(f"{API}/organization/sso", headers=owner, json=_settings(enabled=False)).status_code == 200  # saved, off
    assert "could not be read" in client.post(f"{API}/organization/sso/test", headers=owner, json={"issuer": ISSUER}).json()["error"]["message"]
    idp.down = False
    _turn_on(client, owner)
    # a domain another organisation signs in with is not claimed twice
    other = register(client, email="owner@kaveri.example", org="Kaveri Associates", name="Kiran Rao")
    assert "already used for single sign-on on this server" in client.put(f"{API}/organization/sso", headers=other,
                                                                        json=_settings(domains=["sahyadri.example"])).json()["error"]["message"]


def test_a_member_signs_in_and_is_known_by_the_subject_after(client, team, idp):
    _turn_on(client, team["owner"])
    location = _through(client, idp, ENGINEER, sub="sub-engineer", email_verified=True)
    me = client.get(f"{API}/auth/me", headers=_bearer(_finish(client, location))).json()
    assert me["email"] == ENGINEER and me["role"] == "engineer"
    listed = {u["email"]: u for u in client.get(f"{API}/users", headers=team["owner"]).json()}
    assert listed[ENGINEER]["single_sign_on"] is True and listed["viewer@sahyadri.example"]["single_sign_on"] is False
    assert any(a["summary"] == "Engineer User signed in with single sign-on for the first time" for a in client.get(f"{API}/users/audit", headers=team["owner"]).json())
    # the provider now gives the subject another address at the domain: the subject decides, not the email
    again = _through(client, idp, "e.user@sahyadri.example", sub="sub-engineer", typed=ENGINEER)
    assert client.get(f"{API}/auth/me", headers=_bearer(_finish(client, again))).json()["email"] == ENGINEER
    # and the password still signs them in
    login(client, ENGINEER)


def test_another_subject_with_a_linked_email_is_refused(client, team, idp):
    _turn_on(client, team["owner"])
    _finish(client, _through(client, idp, ENGINEER, sub="sub-engineer"))
    assert _error(_through(client, idp, ENGINEER, sub="sub-someone-else")) == "other_identity"


def test_accounts_are_made_with_the_role_chosen_only_where_allowed(client, owner, idp):
    r = client.post(f"{API}/users/roles", headers=owner, json={"name": "Draughtsman", "permissions": ["design:write", "project:read"]})
    assert r.status_code == 201, r.text
    role = r.json()
    _turn_on(client, owner)
    assert _error(_through(client, idp, "meera@sahyadri.example", sub="sub-meera")) == "no_account"
    _turn_on(client, owner, create_accounts=True, default_role=role["id"])
    location = _through(client, idp, "Meera@Sahyadri.example", sub="sub-meera", name="Meera  Shah")
    me = client.get(f"{API}/auth/me", headers=_bearer(_finish(client, location))).json()
    assert (me["email"], me["full_name"], me["role"], me["role_label"]) == ("meera@sahyadri.example", "Meera Shah", role["id"], "Draughtsman")
    listed = {u["email"]: u for u in client.get(f"{API}/users", headers=owner).json()}
    assert listed["meera@sahyadri.example"]["invited"] is False and listed["meera@sahyadri.example"]["single_sign_on"] is True
    audit = client.get(f"{API}/users/audit", headers=owner).json()
    assert any(a["summary"] == "Meera Shah joined through single sign-on as Draughtsman" for a in audit)
    assert any(a["summary"].endswith("; accounts made as Draughtsman") for a in audit)
    # the role single sign-on gives is not deleted while it does
    r = client.delete(f"{API}/users/roles/{role['id']}", headers=owner)
    assert r.status_code == 409 and "Single sign-on gives Draughtsman" in r.json()["error"]["message"]


def test_an_invited_person_joins_by_signing_in(client, owner, idp):
    r = client.post(f"{API}/users/invitations", headers=owner, json={"full_name": "Ravi Patil", "email": "ravi@sahyadri.example", "role": "reviewer"})
    assert r.status_code == 201, r.text
    _turn_on(client, owner)
    me = client.get(f"{API}/auth/me", headers=_bearer(_finish(client, _through(client, idp, "ravi@sahyadri.example", sub="sub-ravi")))).json()
    assert me["role"] == "reviewer"
    listed = {u["email"]: u for u in client.get(f"{API}/users", headers=owner).json()}
    assert listed["ravi@sahyadri.example"]["invited"] is False
    assert any(a["summary"].endswith("for the first time, accepting the invitation") for a in client.get(f"{API}/users/audit", headers=owner).json())


@pytest.mark.parametrize(("claims", "code"), [
    ({"nonce": "another-sign-in"}, "token"),
    ({"aud": "another-client"}, "token"),
    ({"aud": [CLIENT_ID, "another-client"]}, "token"),  # several audiences and no azp
    ({"iss": "https://idp.elsewhere.example"}, "token"),
    ({"exp": 1_700_000_000}, "token"),
    ({"iat": 4_000_000_000}, "token"),
    ({"email_verified": False}, "unverified"),
    ({"email_verified": "false"}, "unverified"),
    ({"email": "engineer@kaveri.example"}, "email"),
    ({"email": None}, "email"),
])
def test_an_answer_not_for_this_sign_in_is_refused(client, team, idp, claims, code):
    _turn_on(client, team["owner"])
    email = claims.pop("email", ENGINEER)
    assert _error(_through(client, idp, email, typed=ENGINEER, **claims)) == code


def test_a_token_not_signed_by_the_provider_is_refused(client, team, idp, monkeypatch):
    _turn_on(client, team["owner"])
    real = idp.sign
    monkeypatch.setattr(idp, "sign", lambda claims, header=None: real(dict(claims, email="owner@sahyadri.example")).rsplit(".", 1)[0] + "." + real(claims).rsplit(".", 1)[1])
    assert _error(_through(client, idp, ENGINEER)) == "token"
    monkeypatch.setattr(idp, "sign", lambda claims, header=None: real(claims, {"alg": "HS256", "kid": idp.kid}))
    assert _error(_through(client, idp, ENGINEER)) == "token"
    monkeypatch.setattr(idp, "sign", lambda claims, header=None: real(claims, {"alg": "none"}).rsplit(".", 1)[0] + ".")
    assert _error(_through(client, idp, ENGINEER)) == "token"


def test_keys_rotated_at_the_provider_are_fetched_again(client, team, idp):
    _turn_on(client, team["owner"])
    _finish(client, _through(client, idp, ENGINEER))
    idp.kid = "key-2027"
    idp.published = ["key-2026", "key-2027"]
    before = idp.fetches.count(f"{ISSUER}/jwks")
    assert _finish(client, _through(client, idp, ENGINEER)).status_code == 200
    assert idp.fetches.count(f"{ISSUER}/jwks") == before + 1


@pytest.mark.parametrize("methods", [["client_secret_post"], None])
def test_the_client_authenticates_as_the_provider_takes_it(client, team, monkeypatch, methods):
    idp = FakeProvider(monkeypatch, auth_methods=methods)
    if methods is None:
        idp.secret = None
        _turn_on(client, team["owner"], client_secret="")  # a public client: PKCE alone
    else:
        _turn_on(client, team["owner"])
    assert _finish(client, _through(client, idp, ENGINEER)).status_code == 200


def test_the_state_ties_the_sign_in_to_its_browser(client, team, idp):
    _turn_on(client, team["owner"])
    r = client.post(f"{API}/auth/sso/start", json={"email": ENGINEER})
    assert "clp_sso" in r.headers["set-cookie"] and "samesite=lax" in r.headers["set-cookie"].lower() and "httponly" in r.headers["set-cookie"].lower()
    back = idp.authorize(r.json()["url"], "sub-engineer", ENGINEER)
    forged = client.get(f"{API}/auth/sso/callback", params=dict(back, state="another-state"), follow_redirects=False)
    assert _error(forged.headers["location"]) == "expired" and "clp_sso=" in forged.headers["set-cookie"]  # the cookie is deleted
    assert _error(client.get(f"{API}/auth/sso/callback", params=back, follow_redirects=False).headers["location"]) == "expired"  # no cookie now
    client.post(f"{API}/auth/sso/start", json={"email": ENGINEER})
    refused = client.get(f"{API}/auth/sso/callback", params={"error": "access_denied", "state": "x"}, follow_redirects=False)
    assert _error(refused.headers["location"]) == "cancelled"


def test_start_names_only_an_organisation_with_it_on(client, owner, idp):
    assert client.post(f"{API}/auth/sso/start", json={"email": ENGINEER}).status_code == 404
    _turn_on(client, owner)
    url = client.post(f"{API}/auth/sso/start", json={"email": ENGINEER}).json()["url"]
    q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
    assert q["redirect_uri"] == "http://testserver/api/v1/auth/sso/callback" and q["login_hint"] == ENGINEER and len(q["code_challenge"]) == 43
    assert client.post(f"{API}/auth/sso/start", json={"email": "someone@kaveri.example"}).status_code == 404
    _turn_on(client, owner, enabled=False)
    assert client.post(f"{API}/auth/sso/start", json={"email": ENGINEER}).status_code == 404


def test_a_deactivated_member_or_another_organisations_is_not_signed_in(client, team, idp):
    owner = team["owner"]
    _turn_on(client, owner)
    users = {u["email"]: u for u in client.get(f"{API}/users", headers=owner).json()}
    assert client.patch(f"{API}/users/{users[ENGINEER]['id']}", headers=owner, json={"is_active": False}).status_code == 200
    assert _error(_through(client, idp, ENGINEER)) == "deactivated"
    # a person at the domain whose account is in another organisation
    register(client, email="consultant@sahyadri.example", org="Kaveri Associates", name="Kiran Rao")
    assert _error(_through(client, idp, "consultant@sahyadri.example", sub="sub-consultant")) == "no_account"


def test_single_sign_on_stands_in_for_the_password_not_the_second_factor(client, team, idp, monkeypatch):
    now = {"t": 1_900_000_005.0}
    monkeypatch.setattr(twofactor, "clock", lambda: now["t"])
    engineer = team["engineer"]
    secret = client.post(f"{API}/auth/two-factor/setup", headers=engineer, json={"password": PASSWORD}).json()["secret"]
    assert client.post(f"{API}/auth/two-factor/enable", headers=engineer, json={"code": totp.totp(secret, now["t"])}).status_code == 200
    _turn_on(client, team["owner"])
    r = _finish(client, _through(client, idp, ENGINEER))
    assert r.status_code == 202 and r.json()["two_factor_required"] is True
    now["t"] += 60
    r = client.post(f"{API}/auth/login/two-factor", json={"challenge": r.json()["challenge"], "code": totp.totp(secret, now["t"])})
    assert client.get(f"{API}/auth/me", headers=_bearer(r)).json()["email"] == ENGINEER


def test_the_ticket_is_good_once_and_for_nothing_else(client, team, idp):
    _turn_on(client, team["owner"])
    location = _through(client, idp, ENGINEER)
    ticket = _ticket(location)
    # not a password link: it neither shows as one nor sets a password
    assert client.post(f"{API}/auth/password-reset/check", json={"token": ticket}).status_code in (400, 404, 410)
    assert client.post(f"{API}/auth/password-reset/confirm", json={"token": ticket, "password": "Another2026x"}).status_code in (400, 404, 410)
    assert _finish(client, location).status_code == 200
    again = _finish(client, location)
    assert again.status_code == 401 and "expired" in again.json()["error"]["message"]
    assert client.post(f"{API}/auth/sso/finish", json={"ticket": "x" * 43}).status_code == 401
