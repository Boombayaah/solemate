from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Path as PathParam, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from app.models.user import User
from authorization.auth import COOKIE_NAME, get_optional_user
from authorization.settings import settings
from sqlalchemy.orm import Session
from session.database_session import get_db
from app.models.product import Product

BASE = Path(__file__).resolve().parents[1]
templates = Jinja2Templates(directory=str(BASE / "templates"))

router = APIRouter(tags=["pages"])


def _render(
    request: Request,
    template: str,
    user: User | None = None,
    status_code: int = 200,
    **extra,
):
    return templates.TemplateResponse(
        request=request,
        name=template,
        context={
            "request": request,
            "app_name": settings.app_name,
            "user": user,
            **extra,
        },
        status_code=status_code,
    )


def _require_authenticated_page(user: User | None) -> User | RedirectResponse:
    if user is None:
        return RedirectResponse(url="/login", status_code=302)
    return user


def _require_admin_page(
    request: Request, user: User | None
) -> User | HTMLResponse | RedirectResponse:
    if user is None:
        return RedirectResponse(url="/login", status_code=302)
    if user.role != "admin":
        return _render(request, "partials/403.html", user=user, status_code=403)
    return user


@router.get("/", response_class=HTMLResponse)
def home(request: Request, db: Session = Depends(get_db), user: User | None = Depends(get_optional_user)):
    products = db.query(Product).filter_by(is_active=True).order_by(Product.created_at.desc()).limit(6).all()
    return _render(request, "public/home.html", user=user, active_nav="home", products=products)


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request, user: User | None = Depends(get_optional_user)):
    if user is not None:
        target = "/admin/dashboard" if user.role == "admin" else "/katalog"
        return RedirectResponse(url=target, status_code=302)
    return _render(request, "auth/login.html")


@router.get("/signup", response_class=HTMLResponse)
def signup_page(request: Request, user: User | None = Depends(get_optional_user)):
    if user is not None:
        target = "/admin/dashboard" if user.role == "admin" else "/katalog"
        return RedirectResponse(url=target, status_code=302)
    return _render(request, "auth/signup.html")


@router.get("/katalog", response_class=HTMLResponse)
def public_catalog(
    request: Request,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
):
    if user is not None:
        return _render(
            request,
            "user/products.html",
            user=user,
            active_nav="catalog",
        )
    products = db.query(Product).filter_by(is_active=True).order_by(Product.created_at.desc()).all()
    return _render(
        request,
        "public/catalog.html",
        user=user,
        active_nav="catalog",
        products=products,
    )


@router.get("/prediksi", response_class=HTMLResponse)
def prediction_page(
    request: Request,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
):
    guard = _require_authenticated_page(user)
    if isinstance(guard, RedirectResponse):
        return guard
    products = db.query(Product).filter_by(is_active=True).order_by(Product.created_at.desc()).all()
    return _render(
        request,
        "public/prediction.html",
        user=guard,
        active_nav="prediction",
        products=products,
    )


@router.get("/contact-us", response_class=HTMLResponse)
def contact_page(
    request: Request,
    user: User | None = Depends(get_optional_user),
):
    return _render(request, "public/contact.html", user=user, active_nav="contact")


@router.get("/logout")
def logout_page():
    resp = RedirectResponse(url="/login", status_code=302)
    resp.delete_cookie(key=COOKIE_NAME, path="/")
    return resp


# --- User Pages ---


@router.get("/dashboard", response_class=HTMLResponse)
def user_dashboard_redirect(user: User | None = Depends(get_optional_user)):
    guard = _require_authenticated_page(user)
    if isinstance(guard, RedirectResponse):
        return guard
    target = "/admin/dashboard" if guard.role == "admin" else "/katalog"
    return RedirectResponse(url=target, status_code=302)


@router.get("/products", response_class=HTMLResponse)
def user_products(request: Request, user: User | None = Depends(get_optional_user)):
    guard = _require_authenticated_page(user)
    if isinstance(guard, RedirectResponse):
        return guard
    return _render(request, "user/products.html", user=guard, active_nav="products")


@router.get("/products/{product_id}", response_class=HTMLResponse)
def user_product_detail(
    request: Request, product_id: int, user: User | None = Depends(get_optional_user)
):
    guard = _require_authenticated_page(user)
    if isinstance(guard, RedirectResponse):
        return guard
    return _render(
        request,
        "user/product-detail.html",
        user=guard,
        active_nav="products",
        product_id=product_id,
    )


@router.get("/cart", response_class=HTMLResponse)
def user_cart(request: Request, user: User | None = Depends(get_optional_user)):
    guard = _require_authenticated_page(user)
    if isinstance(guard, RedirectResponse):
        return guard
    return _render(request, "user/cart.html", user=guard, active_nav="cart")


@router.get("/checkout", response_class=HTMLResponse)
def user_checkout(request: Request, user: User | None = Depends(get_optional_user)):
    guard = _require_authenticated_page(user)
    if isinstance(guard, RedirectResponse):
        return guard
    return _render(request, "user/checkout.html", user=guard, active_nav="cart")


@router.get("/orders", response_class=HTMLResponse)
def user_orders(request: Request, user: User | None = Depends(get_optional_user)):
    guard = _require_authenticated_page(user)
    if isinstance(guard, RedirectResponse):
        return guard
    return _render(request, "user/orders.html", user=guard, active_nav="orders")


@router.get("/profile", response_class=HTMLResponse)
def user_profile(request: Request, user: User | None = Depends(get_optional_user)):
    guard = _require_authenticated_page(user)
    if isinstance(guard, RedirectResponse):
        return guard
    return _render(request, "user/profile.html", user=guard, active_nav="profile")


# --- Administrator Pages ---


@router.get("/admin/dashboard", response_class=HTMLResponse)
def admin_dashboard(request: Request, user: User | None = Depends(get_optional_user)):
    guard = _require_admin_page(request, user)
    if not isinstance(guard, User):
        return guard
    return _render(request, "admin/dashboard.html", user=guard, active_nav="dashboard")


@router.get("/admin/products", response_class=HTMLResponse)
def admin_products_page(
    request: Request, user: User | None = Depends(get_optional_user)
):
    guard = _require_admin_page(request, user)
    if not isinstance(guard, User):
        return guard
    return _render(request, "admin/products.html", user=guard, active_nav="products")


@router.get("/admin/orders", response_class=HTMLResponse)
def admin_orders_page(request: Request, user: User | None = Depends(get_optional_user)):
    guard = _require_admin_page(request, user)
    if not isinstance(guard, User):
        return guard
    return _render(request, "admin/orders.html", user=guard, active_nav="orders")


@router.get("/admin/shipping")
def admin_shipping_page(
    request: Request, user: User | None = Depends(get_optional_user)
):
    guard = _require_admin_page(request, user)
    if not isinstance(guard, User):
        return guard
    return RedirectResponse(url="/admin/orders", status_code=302)


@router.get("/admin/reports", response_class=HTMLResponse)
def admin_reports_page(
    request: Request, user: User | None = Depends(get_optional_user)
):
    guard = _require_admin_page(request, user)
    if not isinstance(guard, User):
        return guard
    return _render(request, "admin/reports.html", user=guard, active_nav="reports")


@router.get("/admin/customers", response_class=HTMLResponse)
def admin_customers_page(
    request: Request, user: User | None = Depends(get_optional_user)
):
    guard = _require_admin_page(request, user)
    if not isinstance(guard, User):
        return guard
    return _render(request, "admin/customers.html", user=guard, active_nav="customers")


@router.get("/admin/sentiment", response_class=HTMLResponse)
def admin_sentiment_page(
    request: Request, user: User | None = Depends(get_optional_user)
):
    guard = _require_admin_page(request, user)
    if not isinstance(guard, User):
        return guard
    return _render(request, "admin/sentiment.html", user=guard, active_nav="sentiment")


@router.get("/admin/sentiment/{product_id}", response_class=HTMLResponse)
def admin_sentiment_detail_page(
    request: Request,
    product_id: int = PathParam(ge=1),
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
):
    guard = _require_admin_page(request, user)
    if not isinstance(guard, User):
        return guard
    if not db.get(Product, product_id):
        raise HTTPException(404, "Produk tidak ditemukan")
    return _render(
        request,
        "admin/sentiment-detail.html",
        user=guard,
        active_nav="sentiment",
        product_id=product_id,
    )
