from __future__ import annotations

import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response, status
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import current_user, require
from app.core.errors import Conflict, Invalid, Unauthorized
from app.modules.identity import links, roles, service, sso, twofactor
from app.modules.identity.logo import MAX_BYTES
from app.modules.identity.models import Organization, User
from app.modules.identity.permissions import P, permissions_of_user
from app.modules.identity.schemas import (
    AuditOut,
    AuthOptions,
    ChallengeIn,
    InvitationIn,
    InvitationOut,
    LinkInfoOut,
    LinkOut,
    LinkTokenIn,
    MeOut,
    OrganizationOut,
    OrganizationUpdate,
    PasswordChange,
    PasswordConfirm,
    PasswordSetIn,
    PermissionOut,
    RecoveryCodesOut,
    RefreshIn,
    RegisterIn,
    ResetRequestIn,
    RoleIn,
    RoleOut,
    RoleUpdate,
    SetUpSignInOut,
    SsoFinishIn,
    SsoIn,
    SsoOut,
    SsoStartIn,
    SsoStartOut,
    SsoTestIn,
    SsoTestOut,
    TokenPair,
    TwoFactorChallenge,
    TwoFactorCodeIn,
    TwoFactorLoginIn,
    TwoFactorOffIn,
    TwoFactorSetUpChallenge,
    TwoFactorSetupOut,
    UserCreate,
    UserOut,
    UserUpdate,
)
from app.modules.projects.access import audit_visible

auth = APIRouter(prefix="/auth", tags=["auth"])
users = APIRouter(prefix="/users", tags=["users"])
organization = APIRouter(prefix="/organization", tags=["organization"])


def _agent(request: Request) -> str:
    return request.headers.get("user-agent", "")


# The refresh token's two modes (IDN-012, D49). A client that sends ``X-CLP-Session: cookie`` (the web client, the desktop's
# too) gets it as an httpOnly cookie that script cannot read, and none in the body; any other client gets it in the body and
# sends it back in the body, as before. The cookie goes only to the auth endpoints, never cross-site (SameSite=Strict), and a
# cross-origin page cannot send the header without a preflight that CORS refuses.
SESSION_HEADER = "X-CLP-Session"
COOKIE = "clp_refresh"
COOKIE_PATH = "/api/v1/auth"


def _cookie_mode(request: Request) -> bool:
    return request.headers.get(SESSION_HEADER, "").strip().lower() == "cookie"


def _secure(request: Request) -> bool:
    # Secure over HTTPS (behind a proxy, uvicorn's --proxy-headers sets the scheme); the desktop app is plain http on 127.0.0.1.
    return request.url.scheme == "https"


def _issue(request: Request, response: Response, pair: TokenPair) -> TokenPair:
    if not _cookie_mode(request) or pair.refresh_token is None:
        return pair
    response.set_cookie(COOKIE, pair.refresh_token, max_age=get_settings().refresh_token_days * 86400, path=COOKIE_PATH, httponly=True,
                        samesite="strict", secure=_secure(request))
    return pair.model_copy(update={"refresh_token": None})


def _token(request: Request, data: RefreshIn | None) -> str:
    """The refresh token sent: in the body (either mode; a cookie client sends one once, to move a token an earlier version kept),
    else, in cookie mode, the cookie."""
    if data is not None:
        return data.refresh_token
    token = request.cookies.get(COOKIE, "") if _cookie_mode(request) else ""
    if not 20 <= len(token) <= 200:
        raise Unauthorized("Your session has ended. Sign in again.")
    return token


@auth.post("/register", response_model=TokenPair, status_code=status.HTTP_201_CREATED, summary="Create an organisation and its owner")
def register(data: RegisterIn, request: Request, response: Response, db: Session = Depends(get_db, scope="function")) -> TokenPair:
    return _issue(request, response, service.register(db, data, _agent(request)))


CHALLENGED = {202: {"model": TwoFactorChallenge | TwoFactorSetUpChallenge,
                    "description": "The password is right and the account asks for a code: send the challenge to /auth/login/two-factor (IDN-015); "
                                   "or, with two_factor_setup_required, the organisation requires two factors and the account has none: set them "
                                   "up with /auth/login/two-factor/setup and /auth/login/two-factor/enable (IDN-018)"}}


def _tokens_or_challenge(request: Request, response: Response, result: TokenPair | TwoFactorChallenge | TwoFactorSetUpChallenge) -> TokenPair | Response:
    if isinstance(result, (TwoFactorChallenge, TwoFactorSetUpChallenge)):
        return JSONResponse(result.model_dump(), status_code=status.HTTP_202_ACCEPTED)
    return _issue(request, response, result)


@auth.post("/login", response_model=TokenPair, responses=CHALLENGED, summary="OAuth2 password grant: username is the email")
def login(request: Request, response: Response, form: OAuth2PasswordRequestForm = Depends(),
          db: Session = Depends(get_db, scope="function")) -> TokenPair | Response:
    return _tokens_or_challenge(request, response, service.login(db, form.username, form.password, _agent(request)))


@auth.post("/login/two-factor", response_model=TokenPair, summary="The second step of signing in: the challenge and a code (IDN-015)")
def login_two_factor(data: TwoFactorLoginIn, request: Request, response: Response, db: Session = Depends(get_db, scope="function")) -> TokenPair:
    return _issue(request, response, twofactor.complete_sign_in(db, data.challenge, data.code, _agent(request)))


@auth.post("/login/two-factor/setup", response_model=TwoFactorSetupOut,
           summary="Setting up two factors at sign-in, as the organisation requires: the key for the app (IDN-018)")
def login_two_factor_setup(data: ChallengeIn, db: Session = Depends(get_db, scope="function")) -> dict[str, str]:
    return twofactor.begin_at_sign_in(db, data.challenge)


@auth.post("/login/two-factor/enable", response_model=SetUpSignInOut,
           summary="Setting up two factors at sign-in: a code from the app turns them on; the tokens and the recovery codes (IDN-018)")
def login_two_factor_enable(data: TwoFactorLoginIn, request: Request, response: Response, db: Session = Depends(get_db, scope="function")) -> TokenPair:
    return _issue(request, response, twofactor.finish_at_sign_in(db, data.challenge, data.code, _agent(request)))


@auth.post("/refresh", response_model=TokenPair, summary="Rotate the refresh token (from the body, or the cookie with X-CLP-Session: cookie)")
def refresh(request: Request, response: Response, data: RefreshIn | None = None, db: Session = Depends(get_db, scope="function")) -> TokenPair:
    return _issue(request, response, service.refresh(db, _token(request, data), _agent(request)))


@auth.post("/logout", status_code=status.HTTP_204_NO_CONTENT, summary="End this session (the token in the body, or the cookie)")
def logout(request: Request, response: Response, data: RefreshIn | None = None, db: Session = Depends(get_db, scope="function")) -> None:
    token = data.refresh_token if data is not None else request.cookies.get(COOKIE) if _cookie_mode(request) else None
    if _cookie_mode(request):
        response.delete_cookie(COOKIE, path=COOKIE_PATH, httponly=True, samesite="strict", secure=_secure(request))
    if token:
        service.logout(db, token)


def _base(request: Request) -> str:
    """Where links in mail point: CLP_PUBLIC_URL, else the address this request came to."""
    return get_settings().public_url or str(request.base_url)


@auth.get("/options", response_model=AuthOptions, summary="What the sign-in page may offer")
def options(db: Session = Depends(get_db, scope="function")) -> AuthOptions:
    s = get_settings()
    return AuthOptions(self_registration=s.allow_self_registration, password_reset_by_mail=s.mail_enabled, single_sign_on=sso.any_enabled(db))


# Single sign-on (IDN-013). The state cookie goes only to /auth/sso, lives ten minutes and is SameSite=Lax: the provider sends the
# browser back with a top-level GET from its own site, which a Strict cookie would not come with.
@auth.post("/sso/start", response_model=SsoStartOut, summary="Single sign-on: the provider's address for the email's organisation (IDN-013)")
def sso_start(data: SsoStartIn, request: Request, response: Response, db: Session = Depends(get_db, scope="function")) -> SsoStartOut:
    url, cookie, name = sso.start(db, str(data.email), _base(request))
    response.set_cookie(sso.STATE_COOKIE, cookie, max_age=600, path=sso.STATE_PATH, httponly=True, samesite="lax", secure=_secure(request))
    return SsoStartOut(url=url, provider_name=name)


@auth.get("/sso/callback", response_class=RedirectResponse, status_code=status.HTTP_303_SEE_OTHER,
          summary="Single sign-on: the provider sends the browser back here; on to the client with a ticket, or to sign-in with why not")
def sso_callback(request: Request, db: Session = Depends(get_db, scope="function")) -> RedirectResponse:
    params = {k: request.query_params.get(k, "") for k in ("code", "state", "error")}
    try:
        target = sso.callback(db, params, request.cookies.get(sso.STATE_COOKIE), _base(request))
    except Exception:
        sso.log.exception("single sign-on callback failed")
        db.rollback()
        target = f"{_base(request).rstrip('/')}/login#sso_error=provider"
    out = RedirectResponse(target, status_code=status.HTTP_303_SEE_OTHER, headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})
    out.delete_cookie(sso.STATE_COOKIE, path=sso.STATE_PATH, httponly=True, samesite="lax", secure=_secure(request))
    return out


@auth.post("/sso/finish", response_model=TokenPair, responses=CHALLENGED, summary="Single sign-on: the ticket for the session, or the second factor's step")
def sso_finish(data: SsoFinishIn, request: Request, response: Response, db: Session = Depends(get_db, scope="function")) -> TokenPair | Response:
    return _tokens_or_challenge(request, response, sso.finish(db, data.ticket, _agent(request)))


@auth.post("/password-reset", status_code=status.HTTP_202_ACCEPTED, summary="Mail a link to reset a password (IDN-014)")
def request_reset(data: ResetRequestIn, request: Request, tasks: BackgroundTasks, db: Session = Depends(get_db, scope="function")) -> dict[str, str]:
    """The same answer whether or not the email has an account; the mail goes after the answer, so its time says nothing either."""
    if not get_settings().mail_enabled:
        raise Conflict("Password reset by email is not set up here. Ask an administrator of your organisation for a link.")
    message = links.request_reset(db, data.email, _base(request))
    if message is not None:
        tasks.add_task(links.send_quietly, message)
    minutes = get_settings().reset_link_minutes
    return {"message": f"If {data.email} has an account, a link to reset its password is on its way. It works for {minutes} minutes."}


@auth.post("/password-reset/check", response_model=LinkInfoOut, summary="What a password link is for, before it is used")
def check_link(data: LinkTokenIn, db: Session = Depends(get_db, scope="function")) -> dict[str, object]:
    return links.check(db, data.token)


@auth.post("/password-reset/confirm", response_model=TokenPair, responses=CHALLENGED,
           summary="Set the password from an invitation or reset link, and sign in")
def use_link(data: PasswordSetIn, request: Request, response: Response, db: Session = Depends(get_db, scope="function")) -> TokenPair | Response:
    return _tokens_or_challenge(request, response, links.use(db, data.token, data.password, _agent(request)))


@auth.get("/me", response_model=MeOut)
def me(user: User = Depends(current_user)) -> MeOut:
    return MeOut.model_validate({**UserOut.model_validate(user).model_dump(), "organization": user.organization,
                                 "permissions": sorted(p.value for p in permissions_of_user(user)),
                                 "recovery_codes_left": user.recovery_codes_left, "two_factor_since": user.totp_enabled_at})


@auth.post("/two-factor/setup", response_model=TwoFactorSetupOut, summary="A new key for an authenticator app, with its QR code (IDN-015)")
def two_factor_setup(data: PasswordConfirm, user: User = Depends(current_user), db: Session = Depends(get_db, scope="function")) -> dict[str, str]:
    return twofactor.set_up(db, user, data.password)


@auth.post("/two-factor/enable", response_model=RecoveryCodesOut, summary="Turn two-factor sign-in on with a code from the app")
def two_factor_enable(data: TwoFactorCodeIn, user: User = Depends(current_user), db: Session = Depends(get_db, scope="function")) -> dict[str, list[str]]:
    return {"codes": twofactor.turn_on(db, user, data.code)}


@auth.post("/two-factor/recovery-codes", response_model=RecoveryCodesOut, summary="New recovery codes; the old ones stop working")
def two_factor_codes(data: PasswordConfirm, user: User = Depends(current_user), db: Session = Depends(get_db, scope="function")) -> dict[str, list[str]]:
    return {"codes": twofactor.renew_codes(db, user, data.password)}


@auth.post("/two-factor/disable", status_code=status.HTTP_204_NO_CONTENT, summary="Turn two-factor sign-in off (the password and a code)")
def two_factor_disable(data: TwoFactorOffIn, user: User = Depends(current_user), db: Session = Depends(get_db, scope="function")) -> None:
    twofactor.turn_off(db, user, data.password, data.code)


@auth.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(data: PasswordChange, user: User = Depends(current_user), db: Session = Depends(get_db, scope="function")) -> None:
    service.change_password(db, user, data.current_password, data.new_password)


@users.get("", response_model=list[UserOut])
def list_users(user: User = Depends(require(P.USER_MANAGE)), db: Session = Depends(get_db, scope="function")) -> list[User]:
    return service.list_users(db, user.org_id)


@users.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(data: UserCreate, user: User = Depends(require(P.USER_MANAGE)), db: Session = Depends(get_db, scope="function")) -> User:
    return service.create_user(db, user, data)


@users.post("/invitations", response_model=InvitationOut, status_code=status.HTTP_201_CREATED, summary="Invite a person (IDN-014)")
def invite(data: InvitationIn, request: Request, user: User = Depends(require(P.USER_MANAGE)),
           db: Session = Depends(get_db, scope="function")) -> dict[str, object]:
    """Makes the account without a password and mails the invitation; with no mail server, or if the mail fails, the answer
    carries the link to hand over."""
    invited, out = links.invite(db, user, data, _base(request))
    return {**out, "user": invited}


@users.post("/{user_id}/password-link", response_model=LinkOut, summary="Send a user a new invitation or password reset link")
def password_link(user_id: uuid.UUID, request: Request, user: User = Depends(require(P.USER_MANAGE)),
                  db: Session = Depends(get_db, scope="function")) -> dict[str, object]:
    return links.send_link(db, user, user_id, _base(request))


@users.post("/{user_id}/two-factor/reset", response_model=UserOut, summary="Turn off a user's two-factor sign-in, for a lost device (IDN-015)")
def reset_two_factor(user_id: uuid.UUID, user: User = Depends(require(P.USER_MANAGE)), db: Session = Depends(get_db, scope="function")) -> User:
    return twofactor.reset(db, user, user_id)


@users.patch("/{user_id}", response_model=UserOut)
def update_user(user_id: uuid.UUID, data: UserUpdate, user: User = Depends(require(P.USER_MANAGE)), db: Session = Depends(get_db, scope="function")) -> User:
    return service.update_user(db, user, user_id, data)


@users.get("/roles", response_model=list[RoleOut], summary="The system roles and the organisation's own (IDN-011): what each may do")
def list_roles(user: User = Depends(current_user), db: Session = Depends(get_db, scope="function")) -> list[dict[str, object]]:
    return roles.list_roles(db, user)


@users.get("/permissions", response_model=list[PermissionOut], summary="Every permission a role may hold, by group, with what each needs")
def permission_catalogue(_: User = Depends(current_user)) -> list[dict[str, object]]:
    return roles.permission_catalogue()


def _role_out(db: Session, user: User, role_id: uuid.UUID) -> dict[str, object]:
    return next(r for r in roles.list_roles(db, user) if r["id"] == role_id)


@users.post("/roles", response_model=RoleOut, status_code=status.HTTP_201_CREATED, summary="Define one of the organisation's own roles")
def create_role(data: RoleIn, user: User = Depends(require(P.USER_MANAGE)), db: Session = Depends(get_db, scope="function")) -> dict[str, object]:
    r = roles.create_role(db, user, data.name, data.description, data.permissions)
    return _role_out(db, user, r.id)


@users.patch("/roles/{role_id}", response_model=RoleOut, summary="Rename a custom role or change what it may do; its holders change at once")
def update_role(role_id: uuid.UUID, data: RoleUpdate, user: User = Depends(require(P.USER_MANAGE)),
                db: Session = Depends(get_db, scope="function")) -> dict[str, object]:
    roles.update_role(db, user, role_id, data.model_dump(exclude_unset=True, exclude_none=True))
    return _role_out(db, user, role_id)


@users.delete("/roles/{role_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a custom role no one holds")
def delete_role(role_id: uuid.UUID, user: User = Depends(require(P.USER_MANAGE)), db: Session = Depends(get_db, scope="function")) -> Response:
    roles.delete_role(db, user, role_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@users.get("/audit", response_model=list[AuditOut])
def audit_log(limit: int = 50, user: User = Depends(require(P.AUDIT_READ)), db: Session = Depends(get_db, scope="function")) -> list[object]:
    return list(service.recent_audit(db, user.org_id, min(max(limit, 1), 200), audit_visible(user)))


@organization.get("", response_model=OrganizationOut, summary="Your organisation: its details and letterhead")
def get_organization(user: User = Depends(current_user), db: Session = Depends(get_db, scope="function")) -> Organization:
    return service.get_organization(db, user.org_id)


@organization.patch("", response_model=OrganizationOut, summary="Change the organisation's details and letterhead (PLAT-017)")
def update_organization(data: OrganizationUpdate, user: User = Depends(require(P.ORG_MANAGE)), db: Session = Depends(get_db, scope="function")) -> Organization:
    return service.update_organization(db, user, data)


@organization.get("/sso", response_model=SsoOut, summary="Single sign-on: the organisation's provider (IDN-013); never the client secret")
def get_sso(request: Request, user: User = Depends(require(P.ORG_MANAGE)), db: Session = Depends(get_db, scope="function")) -> dict[str, object]:
    return sso.settings_out(db, user.org_id, _base(request))


@organization.put("/sso", response_model=SsoOut, summary="Set single sign-on: the provider, the client, the domains, and whether accounts are made")
def put_sso(data: SsoIn, request: Request, user: User = Depends(require(P.ORG_MANAGE)), db: Session = Depends(get_db, scope="function")) -> dict[str, object]:
    sso.save(db, user, data)
    return sso.settings_out(db, user.org_id, _base(request))


@organization.post("/sso/test", response_model=SsoTestOut, summary="Read a provider's discovery document and keys, as single sign-on would")
def test_sso(data: SsoTestIn, user: User = Depends(require(P.ORG_MANAGE))) -> dict[str, object]:
    return sso.test(data.issuer)


@organization.get("/logo", summary="The organisation's logo (PNG), as reports print it", response_class=Response,
                  responses={200: {"content": {"image/png": {}}}, 404: {"description": "No logo"}})
def get_logo(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db, scope="function")) -> Response:
    png, digest = service.logo_of(db, user.org_id)
    etag = f'"{digest}"'
    headers = {"ETag": etag, "Cache-Control": "private, no-cache"}
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=status.HTTP_304_NOT_MODIFIED, headers=headers)
    return Response(png, media_type="image/png", headers=headers)


@organization.put("/logo", response_model=OrganizationOut, summary="Replace the logo: the request body is a PNG or JPEG image, at most 2 MB")
async def put_logo(request: Request, user: User = Depends(require(P.ORG_MANAGE)), db: Session = Depends(get_db, scope="function")) -> Organization:
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > MAX_BYTES:
        raise Invalid(f"The logo is {int(declared) / 1048576:.1f} MB; the limit is 2 MB. Save it smaller and upload it again.")
    raw = bytearray()
    async for chunk in request.stream():
        raw += chunk
        if len(raw) > MAX_BYTES:
            raise Invalid("The logo is larger than 2 MB. Save it smaller and upload it again.")
    if not raw:
        raise Invalid("Send the image as the body of the request.")
    return await run_in_threadpool(service.set_logo, db, user, bytes(raw))  # decoding and redrawing the image is not for the event loop


@organization.delete("/logo", response_model=OrganizationOut, summary="Remove the logo; reports print without one")
def delete_logo(user: User = Depends(require(P.ORG_MANAGE)), db: Session = Depends(get_db, scope="function")) -> Organization:
    return service.remove_logo(db, user)
