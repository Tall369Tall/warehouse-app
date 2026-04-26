"""add arc fields to map_edges

Revision ID: a3c9f8b0d4e2
Revises: 7efdc48ea3de
Create Date: 2026-04-26 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a3c9f8b0d4e2'
down_revision: Union[str, None] = '7efdc48ea3de'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add columns for arc/curve support
    op.add_column('map_edges', sa.Column('edge_type', sa.String(length=32), nullable=False, server_default='straight'))
    op.add_column('map_edges', sa.Column('control_x', sa.Float(), nullable=True))
    op.add_column('map_edges', sa.Column('control_y', sa.Float(), nullable=True))
    op.add_column('map_edges', sa.Column('curve_radius_m', sa.Float(), nullable=True))
    op.add_column('map_edges', sa.Column('curve_speed_factor', sa.Float(), nullable=True, server_default=sa.text('1.0')))


def downgrade() -> None:
    op.drop_column('map_edges', 'curve_speed_factor')
    op.drop_column('map_edges', 'curve_radius_m')
    op.drop_column('map_edges', 'control_y')
    op.drop_column('map_edges', 'control_x')
    op.drop_column('map_edges', 'edge_type')
