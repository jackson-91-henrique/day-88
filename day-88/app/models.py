"""Modelo da tabela `cafe` (mesmo esquema do cafes.db usado na API do dia 66)."""
from sqlalchemy import Boolean, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from .extensions import db


class Cafe(db.Model):
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(250), unique=True, nullable=False)
    map_url: Mapped[str] = mapped_column(String(500), nullable=False)
    img_url: Mapped[str] = mapped_column(String(500), nullable=False)
    location: Mapped[str] = mapped_column(String(250), nullable=False)
    seats: Mapped[str] = mapped_column(String(250), nullable=False)
    has_toilet: Mapped[bool] = mapped_column(Boolean, nullable=False)
    has_wifi: Mapped[bool] = mapped_column(Boolean, nullable=False)
    has_sockets: Mapped[bool] = mapped_column(Boolean, nullable=False)
    can_take_calls: Mapped[bool] = mapped_column(Boolean, nullable=False)
    coffee_price: Mapped[str | None] = mapped_column(String(250), nullable=True)
    # Nome do arquivo da cópia local (pasta app/static/fotos). Vazio = ainda não há foto copiada.
    foto_local: Mapped[str | None] = mapped_column(String(250), nullable=True)
    # Motivo da última falha ao copiar a foto. Fica vazio quando a cópia existe.
    foto_erro: Mapped[str | None] = mapped_column(String(500), nullable=True)

    @property
    def remote_score(self) -> int:
        """Quantos dos 3 itens essenciais para trabalho remoto o café tem."""
        return sum([bool(self.has_wifi), bool(self.has_sockets), bool(self.can_take_calls)])

    def to_dict(self) -> dict:
        return {column.name: getattr(self, column.name) for column in self.__table__.columns}
