"""Diccionario de variables del experimento (B2, docs/diseno-api.md §14.2): columna experimento.diccionario.

Solo cambia cómo se muestran los nombres y los valores de las variables; no interviene en el entrenamiento ni en las
estimaciones, así que queda fuera del disparador de la evaluación única (matiz D-2).

Revisión: 0002
Anterior: 0001
Fecha: 2026-12-03
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("experimento", sa.Column("diccionario", JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column("experimento", "diccionario")
