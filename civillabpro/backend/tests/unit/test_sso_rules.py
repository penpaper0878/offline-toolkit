"""The single sign-on rules (IDN-013): the settings, the ID token's claims, the email and the name."""

import pytest

from app.modules.identity.domain import sso

ISS, CLIENT, NONCE, NOW = "https://login.example.in/tenant/v2.0", "clp-client", "n-0123", 1_900_000_000.0


def _claims(**kw):
    out = {"iss": ISS, "aud": CLIENT, "sub": "abc", "nonce": NONCE, "iat": NOW - 5, "exp": NOW + 300}
    out.update(kw)
    return {k: v for k, v in out.items() if v is not None}


def test_good_settings_pass_and_bad_ones_say_why():
    assert sso.settings_problems(ISS, CLIENT, ["sahyadri.in"], set()) == []
    assert sso.issuer_problem("http://localhost:8080/realms/clp", loopback_http=True) is None  # trying a provider out on this machine
    assert "https://" in sso.issuer_problem("http://localhost:8080/realms/clp")  # in production
    assert "https://" in sso.issuer_problem("http://login.example.in")
    assert "no query" in sso.issuer_problem(f"{ISS}#x")
    assert "no query" in sso.issuer_problem("https://user:pw@login.example.in")
    assert "address such as" in sso.issuer_problem("login.example.in")
    problems = sso.settings_problems("ftp://x", "", ["gmail.com", "not a domain", "kaveri.in"], {"kaveri.in"})
    assert len(problems) == 5
    assert "kaveri.in is already used" in problems[-1]
    assert "At most 20 domains." in sso.settings_problems(ISS, CLIENT, [f"d{i}.in" for i in range(21)], set())
    assert sso.clean_domains([" @Sahyadri.IN. ", "sahyadri.in", "", "design.sahyadri.in"]) == ["sahyadri.in", "design.sahyadri.in"]


@pytest.mark.parametrize(("change", "problem"), [
    ({}, None),
    ({"iss": ISS + "/"}, "issued by another issuer"),
    ({"aud": "someone-else"}, "not for this client"),
    ({"aud": [CLIENT]}, None),
    ({"aud": [CLIENT, "api"]}, "for several clients"),
    ({"aud": [CLIENT, "api"], "azp": CLIENT}, None),
    ({"exp": NOW - 121}, "expired"),
    ({"exp": NOW - 119}, None),  # two minutes of clock difference allowed
    ({"exp": True}, "expired"),
    ({"iat": NOW + 121}, "issued in the future"),
    ({"iat": None}, "issued in the future"),
    ({"nonce": "other"}, "nonce"),
    ({"nonce": None}, "nonce"),
    ({"sub": ""}, "no subject"),
    ({"sub": "x" * 256}, "no subject"),
])
def test_the_token_must_be_for_this_sign_in(change, problem):
    found = sso.claims_problem(_claims(**change), ISS, CLIENT, NONCE, NOW)
    assert found == problem if problem is None else problem in found


def test_the_email_must_be_the_organisations_and_not_unverified():
    domains = ["sahyadri.in"]
    assert sso.email_problem({"email": "Asha@Sahyadri.in", "email_verified": True}, domains) == (None, "asha@sahyadri.in")
    assert sso.email_problem({"email": "asha@sahyadri.in"}, domains) == (None, "asha@sahyadri.in")  # not sent: the provider's own domain
    assert sso.email_problem({"email": "asha@sahyadri.in", "email_verified": False}, domains)[0] == "unverified"
    assert sso.email_problem({"email": "asha@sahyadri.in", "email_verified": "false"}, domains)[0] == "unverified"
    assert sso.email_problem({"email": "asha@design.sahyadri.in"}, domains)[0] == "email"  # a subdomain is not the domain
    assert sso.email_problem({"email": "asha@gmail.com"}, domains)[0] == "email"
    assert sso.email_problem({}, domains) == ("email", "")
    assert sso.email_problem({"email": 7}, domains) == ("email", "")


def test_the_name_and_the_subject():
    assert sso.display_name({"name": " Meera   Shah "}, "m@s.in") == "Meera Shah"
    assert sso.display_name({"given_name": "Meera", "family_name": "Shah"}, "m@s.in") == "Meera Shah"
    assert sso.display_name({}, "meera.shah@s.in") == "meera.shah"
    assert sso.subject_key(ISS, "abc") == f"{ISS} abc"
    assert set(sso.ERRORS) >= {"cancelled", "expired", "provider", "token", "email", "unverified", "no_account", "deactivated", "other_identity", "off"}
