# Copyright 2026 The Wazo Authors  (see the AUTHORS file)
# SPDX-License-Identifier: GPL-3.0-or-later

from uuid import uuid4

import sqlalchemy as sa
from hamcrest import assert_that, equal_to, has_entries

from .helpers.base import DB_URI, DBIntegrationTest
from .helpers.constants import MASTER_TENANT, OTHER_TENANT

REVISION_BEFORE_RECORDING_TENANT = '873f6d79ba39'
ALEMBIC = (
    'cd /usr/src/wazo-call-logd'
    ' && python3 -m alembic.config -c wazo_call_logd/database/alembic.ini {}'
)


class TestRecordingTenantMigration(DBIntegrationTest):
    def setUp(self):
        super().setUp()
        self.engine = sa.create_engine(
            DB_URI.format(port=self.service_port(5432, 'postgres'))
        )
        self.addCleanup(self.engine.dispose)

    def _alembic(self, *args):
        command = ['sh', '-c', ALEMBIC.format(' '.join(args))]
        rc = self.docker_exec(
            command, service_name='postgres', return_attr='returncode'
        )
        assert_that(rc, equal_to(0), f'alembic {" ".join(args)}')

    def _execute(self, statement, **params):
        with self.engine.begin() as connection:
            result = connection.execute(sa.text(statement), params)
            return result.fetchall() if result.returns_rows else []

    def _insert_call_log(self, tenant_uuid):
        return self._execute(
            'INSERT INTO call_logd_call_log (date, tenant_uuid) '
            'VALUES (now(), :tenant_uuid) RETURNING id',
            tenant_uuid=str(tenant_uuid),
        )[0][0]

    def _insert_recording(self, call_log_id):
        recording_uuid = str(uuid4())
        self._execute(
            'INSERT INTO call_logd_recording (uuid, start_time, end_time, path, call_log_id) '
            'VALUES (:uuid, now(), now(), :path, :call_log_id)',
            uuid=recording_uuid,
            path=f'/tmp/{recording_uuid}',
            call_log_id=call_log_id,
        )
        return recording_uuid

    def _tenants_by_recording(self):
        rows = self._execute('SELECT uuid, tenant_uuid FROM call_logd_recording')
        return {str(uuid): tenant and str(tenant) for uuid, tenant in rows}

    def _nullable(self, column):
        return self._execute(
            'SELECT is_nullable FROM information_schema.columns '
            "WHERE table_name = 'call_logd_recording' AND column_name = :column",
            column=column,
        )[0][0]

    def _foreign_keys(self):
        rows = self._execute(
            'SELECT a.attname, c.confrelid::regclass::text, c.confdeltype '
            'FROM pg_constraint c '
            'JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = c.conkey[1] '
            "WHERE c.conrelid = 'call_logd_recording'::regclass AND c.contype = 'f'"
        )
        return {column: (table, on_delete) for column, table, on_delete in rows}

    def test_recordings_take_their_call_log_tenant(self):
        self._alembic('downgrade', REVISION_BEFORE_RECORDING_TENANT)
        self.addCleanup(self._alembic, 'upgrade', 'head')
        master_call_log_id = self._insert_call_log(MASTER_TENANT)
        other_call_log_id = self._insert_call_log(OTHER_TENANT)
        master_recording = self._insert_recording(master_call_log_id)
        other_recording = self._insert_recording(other_call_log_id)

        self._alembic('upgrade', 'head')

        assert_that(
            self._tenants_by_recording(),
            equal_to(
                {
                    master_recording: str(MASTER_TENANT),
                    other_recording: str(OTHER_TENANT),
                }
            ),
        )
        assert_that(self._nullable('tenant_uuid'), equal_to('NO'))
        assert_that(self._nullable('call_log_id'), equal_to('YES'))
        assert_that(
            self._foreign_keys(),
            has_entries(
                tenant_uuid=('call_logd_tenant', 'c'),
                call_log_id=('call_logd_call_log', 'c'),
            ),
        )

        unlinked_recording = str(uuid4())
        self._execute(
            'INSERT INTO call_logd_recording '
            '(uuid, start_time, end_time, path, call_log_id, tenant_uuid) '
            'VALUES (:uuid, now(), now(), NULL, NULL, :tenant_uuid)',
            uuid=unlinked_recording,
            tenant_uuid=str(OTHER_TENANT),
        )

        self._alembic('downgrade', '-1')

        assert_that(
            self._tenants_by_recording(),
            equal_to(
                {
                    master_recording: str(MASTER_TENANT),
                    other_recording: str(OTHER_TENANT),
                    unlinked_recording: str(OTHER_TENANT),
                }
            ),
        )
        assert_that(self._nullable('tenant_uuid'), equal_to('YES'))
        assert_that(self._nullable('call_log_id'), equal_to('YES'))
        assert_that(
            self._foreign_keys(),
            has_entries(tenant_uuid=('call_logd_tenant', 'c')),
        )
        recording_of_previous_code = self._insert_recording(master_call_log_id)
        self._execute(
            'UPDATE call_logd_recording SET tenant_uuid = :tenant_uuid '
            'WHERE uuid = :uuid',
            tenant_uuid=str(OTHER_TENANT),
            uuid=master_recording,
        )

        self._alembic('upgrade', 'head')

        assert_that(
            self._tenants_by_recording(),
            equal_to(
                {
                    master_recording: str(OTHER_TENANT),
                    other_recording: str(OTHER_TENANT),
                    unlinked_recording: str(OTHER_TENANT),
                    recording_of_previous_code: str(MASTER_TENANT),
                }
            ),
        )
        assert_that(self._nullable('tenant_uuid'), equal_to('NO'))
