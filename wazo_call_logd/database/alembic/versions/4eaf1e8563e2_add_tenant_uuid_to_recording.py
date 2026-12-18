# Copyright 2026 The Wazo Authors  (see the AUTHORS file)
# SPDX-License-Identifier: GPL-3.0-or-later

"""add tenant_uuid to recording

Revision ID: 4eaf1e8563e2
Revises: 873f6d79ba39

"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

# revision identifiers, used by Alembic.
revision = '4eaf1e8563e2'
down_revision = '873f6d79ba39'

RECORDING_TABLE = 'call_logd_recording'
TENANT_FKEY = 'call_logd_recording_tenant_uuid_fkey'


def upgrade():
    # NOTE: the column and its foreign key survive a downgrade (see downgrade)
    inspector = sa.inspect(op.get_bind())
    columns = {column['name'] for column in inspector.get_columns(RECORDING_TABLE)}
    if 'tenant_uuid' not in columns:
        op.add_column(RECORDING_TABLE, sa.Column('tenant_uuid', UUID()))

    op.execute(
        'UPDATE call_logd_recording SET tenant_uuid = call_logd_call_log.tenant_uuid '
        'FROM call_logd_call_log '
        'WHERE call_logd_recording.call_log_id = call_logd_call_log.id '
        'AND call_logd_recording.tenant_uuid IS NULL'
    )
    op.alter_column(RECORDING_TABLE, 'tenant_uuid', nullable=False)

    foreign_keys = {fk['name'] for fk in inspector.get_foreign_keys(RECORDING_TABLE)}
    if TENANT_FKEY not in foreign_keys:
        op.create_foreign_key(
            TENANT_FKEY,
            RECORDING_TABLE,
            'call_logd_tenant',
            ['tenant_uuid'],
            ['uuid'],
            ondelete='CASCADE',
        )
    op.alter_column(RECORDING_TABLE, 'call_log_id', nullable=True)


def downgrade():
    # NOTE: deletes nothing; the previous code inserts recordings without a tenant
    op.alter_column(RECORDING_TABLE, 'tenant_uuid', nullable=True)
