from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from session.database_session import Base


class PredictionHistory(Base):
    __tablename__ = "riwayat_prediksi_ai"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"), nullable=True, index=True
    )
    umur: Mapped[int] = mapped_column(Integer, nullable=False)
    jenis_kelamin: Mapped[str] = mapped_column(String(20), nullable=False)
    panjang_kaki: Mapped[float] = mapped_column(Float, nullable=False)
    aktivitas: Mapped[str] = mapped_column(String(40), nullable=False)
    anggaran: Mapped[int] = mapped_column(Integer, nullable=False)
    ukuran_prediksi: Mapped[int] = mapped_column(Integer, nullable=False)
    kategori_prediksi: Mapped[str] = mapped_column(String(40), nullable=False)
    tingkat_keyakinan: Mapped[float] = mapped_column(Float, nullable=False)
    catatan: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
