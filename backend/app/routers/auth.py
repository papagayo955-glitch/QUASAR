import json
from datetime import date
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import Base, get_db
from ..deps import Ctx
from ..models import LoginAttempt, LoginSession, User
from ..security import COOKIE, check_throttle, close_session, hash_password, open_session, verify_password
from ..services.categorize import create_defaults
from ..services.reports import zip_files
from ..services.salary_fr import SalaryInput

router = APIRouter(tags=["account"])


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)


class Registration(Credentials):
    password: str = Field(min_length=12, max_length=200)
    name: str = Field("", max_length=120)
    language: Literal["en", "fr"] = "en"

    @field_validator("password")
    @classmethod
    def varied(cls, v: str) -> str:
        if len(set(v)) < 5:
            raise ValueError("Use a longer or more varied password.")
        return v


def set_cookie(resp: Response, token: str) -> None:
    s = get_settings()
    resp.set_cookie(COOKIE, token, max_age=s.session_days * 86400, httponly=True, secure=s.production, samesite="lax", path="/")


def me_view(u: User) -> dict[str, Any]:
    s = get_settings()
    return {"id": u.id, "email": u.email, "name": u.name, "settings": u.settings, "profile": u.profile, "created_at": u.created_at.isoformat(),
            "ai": {"configured": s.ai_configured, "model": s.ai_model if s.ai_configured else None}}


@router.get("/auth/config")
def auth_config() -> dict[str, bool]:
    return {"registration": get_settings().allow_registration}


@router.post("/auth/register", status_code=201)
def register(body: Registration, request: Request, resp: Response, db: Session = Depends(get_db)) -> dict[str, Any]:
    if not get_settings().allow_registration:
        raise HTTPException(403, "Registration is closed on this server.")
    email = body.email.lower()
    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(409, "An account with this email already exists. Sign in instead.")
    u = User(email=email, password_hash=hash_password(body.password), name=body.name.strip(), settings={"language": body.language}, profile={"country": "FR", "currency": "EUR"})
    db.add(u)
    db.flush()
    create_defaults(db, u.id)
    token = open_session(db, u, request.headers.get("user-agent", ""))
    db.commit()
    set_cookie(resp, token)
    return me_view(u)


@router.post("/auth/login")
def login(body: Credentials, request: Request, resp: Response, db: Session = Depends(get_db)) -> dict[str, Any]:
    key = check_throttle(db, body.email)
    u = db.scalar(select(User).where(User.email == body.email.lower()))
    if not verify_password(body.password, u.password_hash if u else None) or not u:
        db.add(LoginAttempt(key=key))
        db.commit()
        raise HTTPException(401, "Email or password is incorrect.")
    db.execute(delete(LoginAttempt).where(LoginAttempt.key == key))
    token = open_session(db, u, request.headers.get("user-agent", ""))
    db.commit()
    set_cookie(resp, token)
    return me_view(u)


@router.post("/auth/logout", status_code=204)
def logout(request: Request, resp: Response, db: Session = Depends(get_db)) -> None:
    if t := request.cookies.get(COOKIE):
        close_session(db, t)
        db.commit()
    resp.delete_cookie(COOKIE, path="/")


@router.get("/me")
def me(c: Ctx = Depends()) -> dict[str, Any]:
    return me_view(c.user)


class ProfileIn(BaseModel):
    country: str | None = Field(None, pattern="^[A-Z]{2}$")
    city: str | None = Field(None, max_length=80)
    currency: str | None = Field(None, pattern="^[A-Z]{3}$")
    housing: Literal["", "tenant", "owner", "mortgage", "family"] | None = None
    employment: Literal["", "employed", "self_employed", "student", "unemployed", "retired"] | None = None
    contract: Literal["", "cdi", "cdd", "interim", "apprentice", "freelance", "civil_servant"] | None = None
    currencies: list[str] | None = Field(None, max_length=10)
    salary: SalaryInput | None = None


class SettingsIn(BaseModel):
    name: str | None = Field(None, max_length=120)
    language: Literal["en", "fr"] | None = None
    ai_enabled: bool | None = None
    ai_transactions: bool | None = None
    ai_intellect: bool | None = None
    profile: ProfileIn | None = None


@router.patch("/me")
def update_me(body: SettingsIn, c: Ctx = Depends()) -> dict[str, Any]:
    d = body.model_dump(exclude_none=True)
    if "name" in d:
        c.user.name = d.pop("name")
    c.user.profile = {**c.user.profile, **d.pop("profile", {})}
    c.user.settings = {**c.user.settings, **d}
    c.db.commit()
    return me_view(c.user)


class PasswordIn(BaseModel):
    current: str = Field(max_length=200)
    new: str = Field(min_length=12, max_length=200)


@router.post("/me/password", status_code=204)
def change_password(body: PasswordIn, request: Request, resp: Response, c: Ctx = Depends()) -> None:
    if not verify_password(body.current, c.user.password_hash):
        raise HTTPException(403, "The current password is incorrect.")
    c.user.password_hash = hash_password(body.new)
    c.db.execute(delete(LoginSession).where(LoginSession.user_id == c.user.id))  # signs out every device
    set_cookie(resp, open_session(c.db, c.user, request.headers.get("user-agent", "")))
    c.db.commit()


def export_all(db: Session, user: User) -> dict[str, list[dict[str, Any]]]:
    """Every private table, found by its user_id column, so new modules are included automatically."""
    out: dict[str, list[dict[str, Any]]] = {}
    for t in Base.metadata.sorted_tables:
        if "user_id" in t.c and t.name not in ("sessions",):
            rows = db.execute(select(t).where(t.c.user_id == user.id)).mappings().all()
            out[f"{t.schema}.{t.name}"] = [dict(r) for r in rows]
    return out


@router.get("/me/export")
def export(c: Ctx = Depends()) -> Response:
    data = export_all(c.db, c.user)
    account = {"email": c.user.email, "name": c.user.name, "settings": c.user.settings, "profile": c.user.profile}
    files = {f"{k}.json": json.dumps(v, default=str, ensure_ascii=False, indent=1).encode() for k, v in data.items()}
    files["account.json"] = json.dumps(account, ensure_ascii=False, indent=1).encode()
    return Response(zip_files(files), media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="financial-intelligence-{date.today()}.zip"'})


class DeleteIn(BaseModel):
    password: str = Field(max_length=200)


@router.post("/me/delete", status_code=204)
def delete_account(body: DeleteIn, resp: Response, c: Ctx = Depends()) -> None:
    if not verify_password(body.password, c.user.password_hash):
        raise HTTPException(403, "The password is incorrect.")
    c.db.execute(delete(User).where(User.id == c.user.id))  # every private table cascades from users
    c.db.commit()
    resp.delete_cookie(COOKIE, path="/")
