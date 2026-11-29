from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.schemas.auth import RegisterIn, LoginIn, TokenOut, UserOut
from app.models.user import User
from authorization.auth import hash_password, verify_password, create_access_token, get_current_user
from session.database_session import get_db
router=APIRouter(prefix='/api/auth',tags=['authentication'])
@router.post('/register',response_model=UserOut,status_code=201)
def register(data:RegisterIn,db:Session=Depends(get_db)):
    if db.query(User).filter_by(email=data.email.lower()).first(): raise HTTPException(409,'Email sudah terdaftar')
    user=User(name=data.name.strip(),email=data.email.lower(),password_hash=hash_password(data.password),role='user',age=data.age,gender=data.gender,city=data.city)
    db.add(user); db.commit(); db.refresh(user); return user
@router.post('/login',response_model=TokenOut)
def login(data:LoginIn,db:Session=Depends(get_db)):
    user=db.query(User).filter_by(email=data.email.lower()).first()
    if not user or not verify_password(data.password,user.password_hash): raise HTTPException(401,'Email atau password salah')
    return {'access_token':create_access_token(str(user.id),user.role),'user':user}
@router.get('/me',response_model=UserOut)
def me(user:User=Depends(get_current_user)): return user
