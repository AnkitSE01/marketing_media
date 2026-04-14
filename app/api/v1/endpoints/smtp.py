from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.db.session import get_db
from app.models.smtp import UserSmtpSettings
from app.models.user import User
from app.schemas.smtp import UserSmtpCreate, UserSmtpOut
from app.services.encryption import encrypt_secret

router = APIRouter()


def _to_out(row: UserSmtpSettings) -> UserSmtpOut:
    return UserSmtpOut(
        id=row.id,
        label=row.label,
        host=row.host,
        port=row.port,
        username=row.username,
        use_tls=row.use_tls,
        from_email=row.from_email,
        from_name=row.from_name,
        is_active=row.is_active,
        created_at=row.created_at,
        password_set=bool(row.password_encrypted),
    )


@router.get("", response_model=list[UserSmtpOut])
def list_smtp(
    db: Annotated[Session, Depends(get_db)],
    current: Annotated[User, Depends(get_current_user)],
) -> list[UserSmtpOut]:
    rows = db.query(UserSmtpSettings).filter(UserSmtpSettings.user_id == current.id).order_by(UserSmtpSettings.id.desc()).all()
    return [_to_out(r) for r in rows]


@router.post("", response_model=UserSmtpOut, status_code=status.HTTP_201_CREATED)
def create_smtp(
    payload: UserSmtpCreate,
    db: Annotated[Session, Depends(get_db)],
    current: Annotated[User, Depends(get_current_user)],
) -> UserSmtpOut:
    settings = get_settings()
    enc = encrypt_secret(payload.password, settings.secret_key)
    row = UserSmtpSettings(
        user_id=current.id,
        label=payload.label,
        host=payload.host,
        port=payload.port,
        username=payload.username,
        password_encrypted=enc,
        use_tls=payload.use_tls,
        from_email=str(payload.from_email),
        from_name=payload.from_name,
        is_active=payload.is_active,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _to_out(row)


@router.delete("/{smtp_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_smtp(
    smtp_id: int,
    db: Annotated[Session, Depends(get_db)],
    current: Annotated[User, Depends(get_current_user)],
) -> None:
    row = db.query(UserSmtpSettings).filter(UserSmtpSettings.id == smtp_id, UserSmtpSettings.user_id == current.id).first()
    if not row:
        raise HTTPException(status_code=404, detail="SMTP profile not found")
    db.delete(row)
    db.commit()
