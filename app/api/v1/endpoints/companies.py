from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.company import CompanyProfile
from app.models.user import User
from app.schemas.company import CompanyProfileCreate, CompanyProfileOut, CompanyProfileUpdate

router = APIRouter()


@router.get("", response_model=list[CompanyProfileOut])
def list_companies(
    db: Annotated[Session, Depends(get_db)],
    current: Annotated[User, Depends(get_current_user)],
) -> list[CompanyProfile]:
    return db.query(CompanyProfile).filter(CompanyProfile.user_id == current.id).order_by(CompanyProfile.id.desc()).all()


@router.post("", response_model=CompanyProfileOut, status_code=status.HTTP_201_CREATED)
def create_company(
    payload: CompanyProfileCreate,
    db: Annotated[Session, Depends(get_db)],
    current: Annotated[User, Depends(get_current_user)],
) -> CompanyProfile:
    row = CompanyProfile(user_id=current.id, **payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.get("/{company_id}", response_model=CompanyProfileOut)
def get_company(
    company_id: int,
    db: Annotated[Session, Depends(get_db)],
    current: Annotated[User, Depends(get_current_user)],
) -> CompanyProfile:
    row = db.query(CompanyProfile).filter(CompanyProfile.id == company_id, CompanyProfile.user_id == current.id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Company profile not found")
    return row


@router.patch("/{company_id}", response_model=CompanyProfileOut)
def update_company(
    company_id: int,
    payload: CompanyProfileUpdate,
    db: Annotated[Session, Depends(get_db)],
    current: Annotated[User, Depends(get_current_user)],
) -> CompanyProfile:
    row = db.query(CompanyProfile).filter(CompanyProfile.id == company_id, CompanyProfile.user_id == current.id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Company profile not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(row, k, v)
    db.commit()
    db.refresh(row)
    return row


@router.delete("/{company_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_company(
    company_id: int,
    db: Annotated[Session, Depends(get_db)],
    current: Annotated[User, Depends(get_current_user)],
) -> None:
    row = db.query(CompanyProfile).filter(CompanyProfile.id == company_id, CompanyProfile.user_id == current.id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Company profile not found")
    db.delete(row)
    db.commit()
