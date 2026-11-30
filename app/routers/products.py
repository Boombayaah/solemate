from io import BytesIO
import logging
import os
from pathlib import Path
import warnings
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from fastapi import File, UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy.orm import Session

from app.models.product import Product
from app.models.user import User
from app.schemas.product import ProductIn, ProductOut
from authorization.auth import get_current_user, require_admin
from session.database_session import get_db

router = APIRouter(prefix="/api/products", tags=["products"])
logger = logging.getLogger(__name__)
UPLOAD_DIRECTORY = (
    Path(__file__).resolve().parents[1]
    / "static"
    / "images"
    / "products"
    / "uploads"
)
MAX_IMAGE_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_IMAGE_PIXELS = 20_000_000
IMAGE_FORMATS = {
    ".jpg": ("JPEG", "image/jpeg", ".jpg"),
    ".jpeg": ("JPEG", "image/jpeg", ".jpg"),
    ".png": ("PNG", "image/png", ".png"),
    ".webp": ("WEBP", "image/webp", ".webp"),
}


@router.post("/upload-image", status_code=201)
def upload_product_image(
    file: UploadFile = File(...),
    admin: User = Depends(require_admin),
):
    extension = Path(file.filename or "").suffix.lower()
    expected_image = IMAGE_FORMATS.get(extension)
    if expected_image is None:
        file.file.close()
        raise HTTPException(415, "Format foto harus JPG, PNG, atau WebP.")

    expected_format, expected_mime, output_extension = expected_image
    content_type = (file.content_type or "").lower()
    if content_type != expected_mime:
        file.file.close()
        raise HTTPException(
            415, "Jenis konten foto tidak sesuai dengan format berkas."
        )
    if file.size is not None and file.size > MAX_IMAGE_UPLOAD_BYTES:
        file.file.close()
        raise HTTPException(413, "Ukuran foto maksimal 5 MB.")

    try:
        image_bytes = file.file.read(MAX_IMAGE_UPLOAD_BYTES + 1)
    finally:
        file.file.close()
    if len(image_bytes) > MAX_IMAGE_UPLOAD_BYTES:
        raise HTTPException(413, "Ukuran foto maksimal 5 MB.")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(image_bytes)) as image:
                if image.format != expected_format:
                    raise HTTPException(
                        415, "Isi foto tidak sesuai dengan ekstensi berkas."
                    )
                width, height = image.size
                if width * height > MAX_IMAGE_PIXELS:
                    raise HTTPException(
                        413, "Resolusi foto maksimal 20 megapiksel."
                    )
                image.verify()

            with Image.open(BytesIO(image_bytes)) as image:
                image.load()
                image = ImageOps.exif_transpose(image)
                if expected_format == "JPEG" and image.mode not in ("RGB", "L"):
                    image = image.convert("RGB")
                output = BytesIO()
                save_options = (
                    {"quality": 90, "optimize": True}
                    if expected_format == "JPEG"
                    else {"optimize": True}
                )
                image.save(output, format=expected_format, **save_options)
                normalized_image = output.getvalue()
    except HTTPException:
        raise
    except (
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        OSError,
        UnidentifiedImageError,
        ValueError,
    ) as exc:
        raise HTTPException(415, "Foto tidak valid atau tidak dapat diproses.") from exc

    if len(normalized_image) > MAX_IMAGE_UPLOAD_BYTES:
        raise HTTPException(413, "Ukuran foto hasil pemrosesan melebihi 5 MB.")

    filename = f"{uuid4().hex}{output_extension}"
    destination = UPLOAD_DIRECTORY / filename
    temporary_path = destination.with_suffix(destination.suffix + ".tmp")
    try:
        UPLOAD_DIRECTORY.mkdir(parents=True, exist_ok=True)
        with temporary_path.open("xb") as destination_file:
            destination_file.write(normalized_image)
        os.replace(temporary_path, destination)
    except OSError as exc:
        logger.exception("Gagal menyimpan foto produk")
        try:
            temporary_path.unlink()
        except FileNotFoundError:
            pass
        except OSError:
            logger.exception("Gagal menghapus berkas foto sementara")
        raise HTTPException(500, "Foto produk gagal disimpan.") from exc
    return {
        "image_url": f"/static/images/products/uploads/{filename}",
        "message": "Foto produk berhasil diunggah.",
    }


@router.get("", response_model=list[ProductOut])
def products(
    category: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    q = db.query(Product).filter_by(is_active=True)
    if category in ("sport", "casual"):
        q = q.filter_by(category=category)
    return q.order_by(Product.created_at.desc()).all()


@router.get("/{product_id}", response_model=ProductOut)
def get_product(
    product_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    p = db.get(Product, product_id)
    if not p or (not p.is_active and user.role != "admin"):
        raise HTTPException(404, "Produk tidak ditemukan")
    return p


@router.post("", response_model=ProductOut, status_code=201)
def create_product(
    data: ProductIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)
):
    if data.category not in ("sport", "casual"):
        raise HTTPException(422, "Kategori harus olahraga atau kasual")
    p = Product(**data.model_dump())
    db.add(p)
    db.commit()
    db.refresh(p)
    return p


@router.patch("/{product_id}", response_model=ProductOut)
def update_product(
    product_id: int,
    data: ProductIn,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    p = db.get(Product, product_id)
    if not p:
        raise HTTPException(404, "Produk tidak ditemukan")
    if data.category not in ("sport", "casual"):
        raise HTTPException(422, "Kategori tidak valid")
    for k, v in data.model_dump().items():
        setattr(p, k, v)
    db.commit()
    db.refresh(p)
    return p


@router.delete("/{product_id}")
def delete_product(
    product_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)
):
    p = db.get(Product, product_id)
    if not p:
        raise HTTPException(404, "Produk tidak ditemukan")
    p.is_active = False
    db.commit()
    return {"message": "Produk dinonaktifkan"}
