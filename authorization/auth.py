from datetime import datetime, timedelta, timezone
import jwt
from jwt.exceptions import InvalidTokenError
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from authorization.settings import settings
from session.database_session import get_db
from app.models.user import User
pwd_context=CryptContext(schemes=['bcrypt'], deprecated='auto')
bearer_scheme=HTTPBearer(auto_error=True)
def hash_password(password:str)->str: 
    if len(password)<10: raise ValueError('Password minimal 10 karakter')
    return pwd_context.hash(password)
def verify_password(plain:str, hashed:str)->bool:
    return pwd_context.verify(plain,hashed)
def create_access_token(subject:str, role:str)->str:
    exp=datetime.now(timezone.utc)+timedelta(minutes=settings.access_token_expire_minutes)
    return jwt.encode({'sub':subject,'role':role,'exp':exp},settings.secret_key,algorithm='HS256')
def get_current_user(credentials:HTTPAuthorizationCredentials=Depends(bearer_scheme), db:Session=Depends(get_db))->User:
    token=credentials.credentials
    error=HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,detail='Token tidak valid atau kedaluwarsa',headers={'WWW-Authenticate':'Bearer'})
    try:
        payload=jwt.decode(token,settings.secret_key,algorithms=['HS256']); uid=int(payload.get('sub'))
    except (InvalidTokenError,TypeError,ValueError): raise error
    user=db.get(User,uid)
    if not user or not user.is_active: raise error
    return user
def require_admin(user:User=Depends(get_current_user))->User:
    if user.role!='admin': raise HTTPException(status_code=403,detail='Khusus administrator')
    return user
