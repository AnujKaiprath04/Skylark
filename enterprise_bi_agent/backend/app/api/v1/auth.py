import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from jose import jwt, JWTError
from app.database import get_db
from app.core.config import settings
from app.core import security
from app.models import models
from app.schemas import user as user_schema

router = APIRouter()

oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_STR}/auth/login")

def get_current_user(db: Session = Depends(get_db), token: str = Depends(oauth2_scheme)) -> models.User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise credentials_exception
        token_data = user_schema.TokenData(sub=user_id)
    except JWTError:
        raise credentials_exception
    
    try:
        user = db.query(models.User).filter(models.User.id == uuid.UUID(token_data.sub)).first()
    except ValueError:
        raise credentials_exception
    if user is None:
        raise credentials_exception
    return user

@router.post("/register", response_model=user_schema.UserResponse, status_code=status.HTTP_201_CREATED)
def register_user(user_in: user_schema.UserCreate, db: Session = Depends(get_db)):
    # Check if user already exists
    user = db.query(models.User).filter(models.User.email == user_in.email).first()
    if user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A user with this email already exists.",
        )
    
    # Create user
    db_user = models.User(
        email=user_in.email,
        hashed_password=security.get_password_hash(user_in.password),
        full_name=user_in.full_name,
    )
    
    # Assign default role 'Viewer' if it exists, otherwise create it
    viewer_role = db.query(models.Role).filter(models.Role.name == "Viewer").first()
    if not viewer_role:
        viewer_role = models.Role(name="Viewer", description="Default role with read-only access")
        db.add(viewer_role)
        db.commit()
        db.refresh(viewer_role)
        
    db_user.roles.append(viewer_role)
    
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    
    # Audit log
    audit_log = models.AuditLog(
        user_id=db_user.id,
        action="REGISTER",
        details={"email": db_user.email}
    )
    db.add(audit_log)
    db.commit()
    
    return db_user

@router.post("/login", response_model=user_schema.Token)
def login(db: Session = Depends(get_db), form_data: OAuth2PasswordRequestForm = Depends()):
    user = db.query(models.User).filter(models.User.email == form_data.username).first()
    if not user or not security.verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Incorrect email or password",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Inactive user",
        )
    
    # Audit log
    audit_log = models.AuditLog(
        user_id=user.id,
        action="LOGIN",
        details={"email": user.email}
    )
    db.add(audit_log)
    db.commit()
    
    access_token = security.create_access_token(subject=user.id)
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": user
    }

@router.get("/me", response_model=user_schema.UserResponse)
def get_me(current_user: models.User = Depends(get_current_user)):
    return current_user
