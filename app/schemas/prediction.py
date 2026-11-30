from pydantic import BaseModel, ConfigDict, Field
from typing import Literal
from datetime import datetime


class PredictionIn(BaseModel):
    umur: int = Field(ge=15, le=100)
    jenis_kelamin: Literal["Laki-laki", "Perempuan"]
    panjang_kaki: float = Field(ge=20, le=32)
    aktivitas: Literal["Lari", "Kasual", "Formal", "Olahraga"]
    anggaran: int = Field(ge=100000, le=10000000)


class PredictionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    umur: int
    jenis_kelamin: str
    panjang_kaki: float
    aktivitas: str
    anggaran: int
    ukuran_prediksi: int
    kategori_prediksi: str
    tingkat_keyakinan: float
    catatan: str
    created_at: datetime
