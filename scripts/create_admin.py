import argparse
from session.database_session import Base, engine, SessionLocal
import app.models
from app.models.user import User
from authorization.auth import hash_password

p = argparse.ArgumentParser()
p.add_argument("--email", required=True)
p.add_argument("--password", required=True)
p.add_argument("--name", default="Administrator")
a = p.parse_args()
Base.metadata.create_all(engine)
db = SessionLocal()
try:
    email = a.email.lower()
    if db.query(User).filter_by(email=email).first():
        raise SystemExit("Email sudah terdaftar")
    db.add(
        User(
            name=a.name,
            email=email,
            password_hash=hash_password(a.password),
            role="admin",
        )
    )
    db.commit()
    print("Admin dibuat:", email)
finally:
    db.close()
