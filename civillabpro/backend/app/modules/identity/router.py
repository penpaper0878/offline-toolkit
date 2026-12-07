from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.core.database import get_db
from app.core.deps import current_user, require
from app.core.errors import Invalid
from app.modules.identity import service
from app.modules.identity.logo import MAX_BYTES
from app.modules.identity.models import Organization, User
from app.modules.identity.permissions import ROLE_LABELS, ROLE_PERMISSIONS, P, permissions_of
from app.modules.identity.schemas import (
    AuditOut,
    MeOut,
    OrganizationOut,
    OrganizationUpdate,
    PasswordChange,
    RefreshIn,
    RegisterIn,
    TokenPair,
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


@auth.post("/register", response_model=TokenPair, status_code=status.HTTP_201_CREATED, summary="Create an organisation and its owner")
def register(data: RegisterIn, request: Request, db: Session = Depends(get_db, scope="function")) -> TokenPair:
    return service.register(db, data, _agent(request))


@auth.post("/login", response_model=TokenPair, summary="OAuth2 password grant: username is the email")
def login(request: Request, form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db, scope="function")) -> TokenPair:
    return service.login(db, form.username, form.password, _agent(request))


@auth.post("/refresh", response_model=TokenPair, summary="Rotate the refresh token")
def refresh(data: RefreshIn, request: Request, db: Session = Depends(get_db, scope="function")) -> TokenPair:
    return service.refresh(db, data.refresh_token, _agent(request))


@auth.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(data: RefreshIn, db: Session = Depends(get_db, scope="function")) -> None:
    service.logout(db, data.refresh_token)


@auth.get("/me", response_model=MeOut)
def me(user: User = Depends(current_user)) -> MeOut:
    return MeOut.model_validate({**UserOut.model_validate(user).model_dump(), "organization": user.organization,
                                 "permissions": sorted(p.value for p in permissions_of(user.role))})


@auth.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(data: PasswordChange, user: User = Depends(current_user), db: Session = Depends(get_db, scope="function")) -> None:
    service.change_password(db, user, data.current_password, data.new_password)


@users.get("", response_model=list[UserOut])
def list_users(user: User = Depends(require(P.USER_MANAGE)), db: Session = Depends(get_db, scope="function")) -> list[User]:
    return service.list_users(db, user.org_id)


@users.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(data: UserCreate, user: User = Depends(require(P.USER_MANAGE)), db: Session = Depends(get_db, scope="function")) -> User:
    return service.create_user(db, user, data)


@users.patch("/{user_id}", response_model=UserOut)
def update_user(user_id: uuid.UUID, data: UserUpdate, user: User = Depends(require(P.USER_MANAGE)), db: Session = Depends(get_db, scope="function")) -> User:
    return service.update_user(db, user, user_id, data)


@users.get("/roles", summary="System roles and what each may do")
def roles(_: User = Depends(current_user)) -> list[dict[str, object]]:
    return [{"role": r.value, "label": ROLE_LABELS[r], "permissions": sorted(p.value for p in perms)} for r, perms in ROLE_PERMISSIONS.items()]


@users.get("/audit", response_model=list[AuditOut])
def audit_log(limit: int = 50, user: User = Depends(require(P.AUDIT_READ)), db: Session = Depends(get_db, scope="function")) -> list[object]:
    return list(service.recent_audit(db, user.org_id, min(max(limit, 1), 200), audit_visible(user)))


@organization.get("", response_model=OrganizationOut, summary="Your organisation: its details and letterhead")
def get_organization(user: User = Depends(current_user), db: Session = Depends(get_db, scope="function")) -> Organization:
    return service.get_organization(db, user.org_id)


@organization.patch("", response_model=OrganizationOut, summary="Change the organisation's details and letterhead (PLAT-017)")
def update_organization(data: OrganizationUpdate, user: User = Depends(require(P.ORG_MANAGE)), db: Session = Depends(get_db, scope="function")) -> Organization:
    return service.update_organization(db, user, data)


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
