# Copyright 2021-2026 The Wazo Authors  (see the AUTHORS file)
# SPDX-License-Identifier: GPL-3.0-or-later

from datetime import datetime as dt
from datetime import timedelta as td

from hamcrest import assert_that, equal_to, has_length, has_properties, none, not_none

from wazo_call_logd.database.models import CallLog, Export, Recording

from .helpers.base import DBIntegrationTest
from .helpers.constants import MASTER_TENANT, OTHER_TENANT
from .helpers.database import call_log, export, recording, retention
from .helpers.filesystem import FileSystemClient, file_

DEFAULT_DAYS_TO_KEEP = 365


def _days_ago(days):
    return dt.utcnow() - td(days=days)


class _BasePurger(DBIntegrationTest):
    asset = 'purge'

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.filesystem = FileSystemClient(
            execute=cls.docker_exec, service_name='purge-db', root=True
        )
        cls.config_file = '/etc/wazo-purge-db/conf.d/10-enable-plugin.yml'

    def setUp(self):
        super().setUp()
        self.filesystem.remove_file('/tmp/1')
        self.filesystem.remove_file('/tmp/2')
        self.filesystem.remove_file('/tmp/3')
        self._reset_default_config()

    def _reset_default_config(self):
        config = self.dao.config.find_or_create()
        config.retention_cdr_days = 365
        config.retention_export_days = 2
        config.retention_recording_days = 365
        self.dao.config.update(config)

    def _purge(self, days_to_keep):
        command = [
            '/bin/bash',
            '-c',
            f'wazo-purge-db -d {days_to_keep} &> /proc/1/fd/1',
        ]
        rc = self.docker_exec(
            command, service_name='purge-db', return_attr='returncode'
        )
        assert_that(rc, equal_to(0))


class TestCallLogPurger(_BasePurger):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.filesystem.create_file(
            cls.config_file,
            content='enabled_plugins: {purgers:{call-logs: true}}',
        )

    @call_log(**{'id': 1}, date=dt.utcnow() - td(days=1))
    @call_log(**{'id': 2}, date=dt.utcnow() - td(days=2))
    @call_log(**{'id': 3}, date=dt.utcnow() - td(days=3))
    @recording(call_log_id=1, path='/tmp/1')
    @recording(call_log_id=2, path='/tmp/2')
    @recording(call_log_id=3, path='/tmp/3')
    @file_('/tmp/1', service_name='purge-db')
    @file_('/tmp/2', service_name='purge-db')
    @file_('/tmp/3', service_name='purge-db')
    def test_purger(self, *_):
        self._assert_len_call_logs(3)
        self._assert_len_linked_recordings(3)

        days_to_keep = 42
        self._purge(days_to_keep)
        self._assert_len_call_logs(3)
        self._assert_len_linked_recordings(3)

        days_to_keep = 2
        self._purge(days_to_keep)
        self._assert_len_call_logs(1)
        self._assert_len_linked_recordings(1)
        self._assert_len_recordings(3)

        days_to_keep = 0
        self._purge(days_to_keep)
        self._assert_len_call_logs(0)
        self._assert_len_linked_recordings(0)
        self._assert_len_recordings(3)
        assert_that(self.filesystem.path_exists('/tmp/1'))
        assert_that(self.filesystem.path_exists('/tmp/2'))
        assert_that(self.filesystem.path_exists('/tmp/3'))

    @call_log(**{'id': 1}, date=_days_ago(400))
    @recording(call_log_id=1, path=None, start_time=_days_ago(400))
    def test_purger_deletes_recording_without_file(self, *_):
        self._purge(DEFAULT_DAYS_TO_KEEP)

        self._assert_len_call_logs(0)
        self._assert_len_recordings(0)

    def _assert_len_call_logs(self, number):
        result = self.session.query(CallLog).all()
        assert_that(result, has_length(number))

    def _assert_len_recordings(self, number):
        result = self.session.query(Recording).all()
        assert_that(result, has_length(number))

    def _assert_len_linked_recordings(self, number):
        query = self.session.query(Recording).filter(Recording.call_log_id.isnot(None))
        assert_that(query.all(), has_length(number))

    @call_log(
        **{'id': 1}, date=dt.utcnow() - td(days=2), tenant_uuid=str(MASTER_TENANT)
    )
    @call_log(
        **{'id': 2}, date=dt.utcnow() - td(days=4), tenant_uuid=str(MASTER_TENANT)
    )
    @call_log(**{'id': 3}, date=dt.utcnow() - td(days=2), tenant_uuid=str(OTHER_TENANT))
    @retention(tenant_uuid=str(MASTER_TENANT), cdr_days=3)
    def test_purger_by_retention(self, *_):
        result = self.session.query(CallLog).all()
        assert_that(result, has_length(3))

        # When retention < default
        days_to_keep = 365
        self._purge(days_to_keep)
        result = self.session.query(CallLog).all()
        assert_that(result, has_length(2))

        # When retention > default
        days_to_keep = 1
        self._purge(days_to_keep)
        result = self.session.query(CallLog).all()
        assert_that(result, has_length(1))

    @call_log(
        **{'id': 1}, date=dt.utcnow() - td(days=1), tenant_uuid=str(MASTER_TENANT)
    )
    @retention(tenant_uuid=str(MASTER_TENANT), cdr_days=0)
    def test_purger_when_retention_is_zero(self, *_):
        days_to_keep = 365
        self._purge(days_to_keep)
        result = self.session.query(CallLog).all()
        assert_that(result, has_length(0))

    @call_log(
        **{'id': 1}, date=dt.utcnow() - td(days=1), tenant_uuid=str(MASTER_TENANT)
    )
    def test_purger_when_default_days_is_customized(self, *_):
        config = self.dao.config.find_or_create()
        config.retention_cdr_days = 42
        self.dao.config.update(config)
        days_to_keep = 0

        self._purge(days_to_keep)

        result = self.session.query(CallLog).all()
        assert_that(result, has_length(1))


class TestExportPurger(_BasePurger):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.filesystem.create_file(
            cls.config_file,
            content='enabled_plugins: {purgers: {exports: true}}',
        )

    @export(requested_at=dt.utcnow() - td(days=1), path='/tmp/1')
    @export(requested_at=dt.utcnow() - td(days=2), path='/tmp/2')
    @export(requested_at=dt.utcnow() - td(days=3), path='/tmp/3')
    @file_('/tmp/1', service_name='purge-db')
    @file_('/tmp/2', service_name='purge-db')
    @file_('/tmp/3', service_name='purge-db')
    def test_purger(self, *_):
        self._assert_len_export(3)

        days_to_keep = 42
        self._purge(days_to_keep)
        self._assert_len_export(3)
        assert_that(self.filesystem.path_exists('/tmp/1'))
        assert_that(self.filesystem.path_exists('/tmp/2'))
        assert_that(self.filesystem.path_exists('/tmp/3'))

        days_to_keep = 2
        self._purge(days_to_keep)
        self._assert_len_export(1)
        assert_that(self.filesystem.path_exists('/tmp/1'))
        assert_that(not self.filesystem.path_exists('/tmp/2'))
        assert_that(not self.filesystem.path_exists('/tmp/3'))

        days_to_keep = 0
        self._purge(days_to_keep)
        self._assert_len_export(0)
        assert_that(not self.filesystem.path_exists('/tmp/1'))
        assert_that(not self.filesystem.path_exists('/tmp/2'))
        assert_that(not self.filesystem.path_exists('/tmp/3'))

    @export(
        requested_at=dt.utcnow() - td(days=1),
        path='/tmp/1',
        tenant_uuid=str(MASTER_TENANT),
    )
    @export(
        requested_at=dt.utcnow() - td(days=3),
        path='/tmp/2',
        tenant_uuid=str(MASTER_TENANT),
    )
    @export(
        requested_at=dt.utcnow() - td(days=1),
        path='/tmp/3',
        tenant_uuid=str(OTHER_TENANT),
    )
    @retention(tenant_uuid=str(MASTER_TENANT), export_days=3)
    @file_('/tmp/1', service_name='purge-db')
    @file_('/tmp/2', service_name='purge-db')
    @file_('/tmp/3', service_name='purge-db')
    def test_purger_by_retention(self, *_):
        self._assert_len_export(3)

        # When retention < default
        days_to_keep = 365
        self._purge(days_to_keep)
        self._assert_len_export(2)
        assert_that(self.filesystem.path_exists('/tmp/1'))
        assert_that(not self.filesystem.path_exists('/tmp/2'))
        assert_that(self.filesystem.path_exists('/tmp/3'))

        # When retention > default
        days_to_keep = 1
        self._purge(days_to_keep)
        self._assert_len_export(1)
        assert_that(self.filesystem.path_exists('/tmp/1'))
        assert_that(not self.filesystem.path_exists('/tmp/2'))
        assert_that(not self.filesystem.path_exists('/tmp/3'))

    @export(
        requested_at=dt.utcnow() - td(days=2),
        path='/tmp/1',
        tenant_uuid=str(MASTER_TENANT),
    )
    @retention(tenant_uuid=str(MASTER_TENANT), export_days=0)
    @file_('/tmp/1', service_name='purge-db')
    def test_purger_when_retention_is_zero(self, *_):
        days_to_keep = 365
        self._purge(days_to_keep)
        self._assert_len_export(0)
        assert_that(not self.filesystem.path_exists('/tmp/1'))

    @export(requested_at=dt.utcnow() - td(days=2), path='/tmp/42')
    def test_purger_when_file_not_on_filesystem(self, *_):
        assert_that(not self.filesystem.path_exists('/tmp/42'))
        days_to_keep = 0
        self._purge(days_to_keep)
        self._assert_len_export(0)
        assert_that(not self.filesystem.path_exists('/tmp/42'))

    @export(requested_at=dt.utcnow() - td(days=2), path=None)
    def test_purger_when_path_not_set(self, *_):
        days_to_keep = 0
        self._purge(days_to_keep)
        self._assert_len_export(0)

    @export(
        requested_at=dt.utcnow() - td(days=2),
        path='/tmp/1',
        tenant_uuid=str(MASTER_TENANT),
    )
    @file_('/tmp/1', service_name='purge-db')
    def test_purger_when_default_days_is_customized(self, *_):
        config = self.dao.config.find_or_create()
        config.retention_export_days = 42
        self.dao.config.update(config)
        days_to_keep = 0

        self._purge(days_to_keep)

        self._assert_len_export(1)
        assert_that(self.filesystem.path_exists('/tmp/1'))

    def _assert_len_export(self, number):
        result = self.session.query(Export).all()
        assert_that(result, has_length(number))


class TestRecordingPurger(_BasePurger):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.filesystem.create_file(
            cls.config_file,
            content='enabled_plugins: {purgers:{recordings: true}}',
        )

    @call_log(**{'id': 1}, date=dt.utcnow() - td(days=1))
    @call_log(**{'id': 2}, date=dt.utcnow() - td(days=2))
    @call_log(**{'id': 3}, date=dt.utcnow() - td(days=3))
    @recording(call_log_id=1, path='/tmp/1', start_time=_days_ago(1))
    @recording(call_log_id=2, path='/tmp/2', start_time=_days_ago(2))
    @recording(call_log_id=3, path='/tmp/3', start_time=_days_ago(3))
    @file_('/tmp/1', service_name='purge-db')
    @file_('/tmp/2', service_name='purge-db')
    @file_('/tmp/3', service_name='purge-db')
    def test_purger(self, *_):
        self._assert_len_recording_path(3)

        days_to_keep = 42
        self._purge(days_to_keep)
        self._assert_len_recording_path(3)
        assert_that(self.filesystem.path_exists('/tmp/1'))
        assert_that(self.filesystem.path_exists('/tmp/2'))
        assert_that(self.filesystem.path_exists('/tmp/3'))

        days_to_keep = 2
        self._purge(days_to_keep)
        self._assert_len_recording_path(1)
        assert_that(self.filesystem.path_exists('/tmp/1'))
        assert_that(not self.filesystem.path_exists('/tmp/2'))
        assert_that(not self.filesystem.path_exists('/tmp/3'))

        days_to_keep = 0
        self._purge(days_to_keep)
        self._assert_len_recording_path(0)
        assert_that(not self.filesystem.path_exists('/tmp/1'))
        assert_that(not self.filesystem.path_exists('/tmp/2'))
        assert_that(not self.filesystem.path_exists('/tmp/3'))

    @call_log(
        **{'id': 1}, date=dt.utcnow() - td(days=2), tenant_uuid=str(MASTER_TENANT)
    )
    @call_log(
        **{'id': 2}, date=dt.utcnow() - td(days=4), tenant_uuid=str(MASTER_TENANT)
    )
    @call_log(**{'id': 3}, date=dt.utcnow() - td(days=2), tenant_uuid=str(OTHER_TENANT))
    @recording(call_log_id=1, path='/tmp/1', start_time=_days_ago(2))
    @recording(call_log_id=2, path='/tmp/2', start_time=_days_ago(4))
    @recording(call_log_id=3, path='/tmp/3', start_time=_days_ago(2))
    @retention(tenant_uuid=str(MASTER_TENANT), recording_days=3)
    @file_('/tmp/1', service_name='purge-db')
    @file_('/tmp/2', service_name='purge-db')
    @file_('/tmp/3', service_name='purge-db')
    def test_purger_by_retention(self, *_):
        self._assert_len_recording_path(3)

        # When retention < default
        days_to_keep = 365
        self._purge(days_to_keep)
        self._assert_len_recording_path(2)
        assert_that(self.filesystem.path_exists('/tmp/1'))
        assert_that(not self.filesystem.path_exists('/tmp/2'))
        assert_that(self.filesystem.path_exists('/tmp/3'))

        # When retention > default
        days_to_keep = 1
        self._purge(days_to_keep)
        self._assert_len_recording_path(1)
        assert_that(self.filesystem.path_exists('/tmp/1'))
        assert_that(not self.filesystem.path_exists('/tmp/2'))
        assert_that(not self.filesystem.path_exists('/tmp/3'))

    @call_log(
        **{'id': 1}, date=dt.utcnow() - td(days=1), tenant_uuid=str(MASTER_TENANT)
    )
    @recording(call_log_id=1, path='/tmp/1', start_time=_days_ago(1))
    @retention(tenant_uuid=str(MASTER_TENANT), recording_days=0)
    @file_('/tmp/1', service_name='purge-db')
    def test_purger_when_retention_is_zero(self, *_):
        days_to_keep = 365
        self._purge(days_to_keep)
        self._assert_len_recording_path(0)
        assert_that(not self.filesystem.path_exists('/tmp/1'))

    @call_log(**{'id': 1})
    @recording(call_log_id=1, path='/tmp/1')
    def test_purger_when_file_not_on_filesystem(self, *_):
        assert_that(not self.filesystem.path_exists('/tmp/1'))
        days_to_keep = 0
        self._purge(days_to_keep)
        self._assert_len_recording_path(0)
        assert_that(not self.filesystem.path_exists('/tmp/1'))

    @call_log(
        **{'id': 1}, date=dt.utcnow() - td(days=1), tenant_uuid=str(MASTER_TENANT)
    )
    @recording(call_log_id=1, path='/tmp/1', start_time=_days_ago(1))
    @file_('/tmp/1', service_name='purge-db')
    def test_purger_when_default_days_is_customizedd(self, *_):
        config = self.dao.config.find_or_create()
        config.retention_cdr_days = 42
        config.retention_recording_days = 42
        self.dao.config.update(config)
        days_to_keep = 0

        self._purge(days_to_keep)

        self._assert_len_recording_path(1)
        assert_that(self.filesystem.path_exists('/tmp/1'))

    @recording(
        call_log_id=None,
        tenant_uuid=MASTER_TENANT,
        path='/tmp/1',
        start_time=_days_ago(2556),
    )
    @recording(
        call_log_id=None,
        tenant_uuid=MASTER_TENANT,
        path='/tmp/2',
        start_time=_days_ago(2000),
    )
    @retention(tenant_uuid=str(MASTER_TENANT), recording_days=2555)
    @file_('/tmp/1', service_name='purge-db')
    @file_('/tmp/2', service_name='purge-db')
    def test_purger_deletes_unlinked_recording_past_retention(self, older, younger, *_):
        self._purge(DEFAULT_DAYS_TO_KEEP)

        assert_that(not self.filesystem.path_exists('/tmp/1'))
        assert_that(self.session.get(Recording, older['uuid']), none())
        assert_that(self.filesystem.path_exists('/tmp/2'))
        assert_that(
            self.session.get(Recording, younger['uuid']),
            has_properties(path='/tmp/2', call_log_id=None),
        )

    @call_log(**{'id': 1}, date=_days_ago(10))
    @recording(call_log_id=1, path='/tmp/1', start_time=_days_ago(10))
    @retention(tenant_uuid=str(MASTER_TENANT), recording_days=3)
    @file_('/tmp/1', service_name='purge-db')
    def test_purger_keeps_linked_recording_row(self, recording, *_):
        self._purge(DEFAULT_DAYS_TO_KEEP)

        assert_that(not self.filesystem.path_exists('/tmp/1'))
        assert_that(
            self.session.get(Recording, recording['uuid']),
            has_properties(path=None, call_log_id=1),
        )

    @recording(
        call_log_id=None,
        tenant_uuid=MASTER_TENANT,
        path='/tmp/1',
        start_time=_days_ago(4),
    )
    @recording(
        call_log_id=None,
        tenant_uuid=OTHER_TENANT,
        path='/tmp/2',
        start_time=_days_ago(4),
    )
    @retention(tenant_uuid=str(MASTER_TENANT), recording_days=3)
    @file_('/tmp/1', service_name='purge-db')
    @file_('/tmp/2', service_name='purge-db')
    def test_purger_applies_retention_to_its_tenant_only(
        self, master_recording, other_recording, *_
    ):
        self._purge(DEFAULT_DAYS_TO_KEEP)

        assert_that(not self.filesystem.path_exists('/tmp/1'))
        assert_that(self.session.get(Recording, master_recording['uuid']), none())
        assert_that(self.filesystem.path_exists('/tmp/2'))
        assert_that(
            self.session.get(Recording, other_recording['uuid']),
            has_properties(path='/tmp/2', tenant_uuid=OTHER_TENANT),
        )

    @call_log(**{'id': 1}, date=_days_ago(10))
    @recording(call_log_id=1, path='/tmp/1', start_time=_days_ago(2))
    @retention(tenant_uuid=str(MASTER_TENANT), recording_days=3)
    @file_('/tmp/1', service_name='purge-db')
    def test_purger_cuts_off_on_recording_start_time(self, recording, *_):
        self._purge(DEFAULT_DAYS_TO_KEEP)

        assert_that(self.filesystem.path_exists('/tmp/1'))
        assert_that(
            self.session.get(Recording, recording['uuid']),
            has_properties(path='/tmp/1', call_log_id=1),
        )

    def _assert_len_recording_path(self, number):
        result = self.session.query(Recording).filter(Recording.path.isnot(None)).all()
        assert_that(result, has_length(number))


class TestPurgersTogether(_BasePurger):
    def _enable(self, *plugins):
        enabled = ', '.join(f'{plugin}: true' for plugin in plugins)
        self.filesystem.create_file(
            self.config_file,
            content=f'enabled_plugins: {{purgers: {{{enabled}}}}}',
        )

    def _assert_outlived_its_call_log(self, recording):
        assert_that(self.session.query(CallLog).all(), has_length(0))
        assert_that(self.filesystem.path_exists('/tmp/1'))
        row = self.session.get(Recording, recording['uuid'])
        assert_that(row, not_none())
        assert_that(row.call_log_id, none())
        assert_that(row.tenant_uuid, equal_to(MASTER_TENANT))
        assert_that(row.path, equal_to('/tmp/1'))

    @call_log(**{'id': 1}, date=dt.utcnow() - td(days=400))
    @recording(
        call_log_id=1,
        path='/tmp/1',
        start_time=dt.utcnow() - td(days=400),
        end_time=dt.utcnow() - td(days=400),
    )
    @retention(tenant_uuid=str(MASTER_TENANT), recording_days=2555)
    @file_('/tmp/1', service_name='purge-db')
    def test_recording_kept_longer_outlives_its_call_log(self, recording, *_):
        self._enable('call-logs', 'recordings')

        self._purge(DEFAULT_DAYS_TO_KEEP)

        self._assert_outlived_its_call_log(recording)

    @call_log(**{'id': 1}, date=dt.utcnow() - td(days=400))
    @recording(
        call_log_id=1,
        path='/tmp/1',
        start_time=dt.utcnow() - td(days=400),
        end_time=dt.utcnow() - td(days=400),
    )
    @retention(tenant_uuid=str(MASTER_TENANT), recording_days=2555)
    @file_('/tmp/1', service_name='purge-db')
    def test_recording_kept_longer_outlives_its_call_log_recordings_first(
        self, recording, *_
    ):
        self._enable('recordings')
        self._purge(DEFAULT_DAYS_TO_KEEP)
        self._enable('call-logs')
        self._purge(DEFAULT_DAYS_TO_KEEP)

        self._assert_outlived_its_call_log(recording)

    @call_log(**{'id': 1}, date=dt.utcnow() - td(days=400))
    @recording(
        call_log_id=1,
        path='/tmp/1',
        start_time=dt.utcnow() - td(days=400),
        end_time=dt.utcnow() - td(days=400),
    )
    @retention(tenant_uuid=str(MASTER_TENANT), recording_days=2555)
    @file_('/tmp/1', service_name='purge-db')
    def test_recording_kept_longer_outlives_its_call_log_call_logs_first(
        self, recording, *_
    ):
        self._enable('call-logs')
        self._purge(DEFAULT_DAYS_TO_KEEP)
        self._enable('recordings')
        self._purge(DEFAULT_DAYS_TO_KEEP)

        self._assert_outlived_its_call_log(recording)

    @call_log(**{'id': 1}, date=dt.utcnow() - td(days=400))
    @recording(
        call_log_id=1,
        path='/tmp/1',
        start_time=dt.utcnow() - td(days=3000),
        end_time=dt.utcnow() - td(days=3000),
    )
    @retention(tenant_uuid=str(MASTER_TENANT), recording_days=2555)
    @file_('/tmp/1', service_name='purge-db')
    def test_recording_past_both_retentions_goes_in_one_run(self, recording, *_):
        self._enable('call-logs', 'recordings')

        self._purge(DEFAULT_DAYS_TO_KEEP)

        assert_that(self.session.query(CallLog).all(), has_length(0))
        assert_that(self.session.get(Recording, recording['uuid']), none())
        assert_that(not self.filesystem.path_exists('/tmp/1'))

    @call_log(**{'id': 1}, date=dt.utcnow() - td(days=40))
    @recording(
        call_log_id=1,
        path='/tmp/1',
        start_time=dt.utcnow() - td(days=40),
        end_time=dt.utcnow() - td(days=40),
    )
    @retention(tenant_uuid=str(MASTER_TENANT), cdr_days=30)
    @file_('/tmp/1', service_name='purge-db')
    def test_recording_without_own_retention_goes_with_its_call_log(
        self, recording, *_
    ):
        self._enable('call-logs', 'recordings')

        self._purge(DEFAULT_DAYS_TO_KEEP)

        assert_that(self.session.query(CallLog).all(), has_length(0))
        assert_that(self.session.get(Recording, recording['uuid']), none())
        assert_that(not self.filesystem.path_exists('/tmp/1'))

    @call_log(**{'id': 1}, date=dt.utcnow() - td(days=40))
    @recording(
        call_log_id=1,
        path='/tmp/1',
        start_time=dt.utcnow() - td(days=40),
        end_time=dt.utcnow() - td(days=40),
    )
    @file_('/tmp/1', service_name='purge-db')
    def test_recording_without_own_retention_follows_customized_default(
        self, recording, *_
    ):
        config = self.dao.config.find_or_create()
        config.retention_cdr_days = 30
        self.dao.config.update(config)
        self._enable('recordings')

        self._purge(DEFAULT_DAYS_TO_KEEP)

        assert_that(not self.filesystem.path_exists('/tmp/1'))
        assert_that(self.session.get(Recording, recording['uuid']).path, none())

    @call_log(**{'id': 1}, date=_days_ago(500))
    @recording(call_log_id=1, path='/tmp/1', start_time=_days_ago(500))
    @file_('/tmp/1', service_name='purge-db')
    def test_recording_without_own_retention_follows_longer_days_to_keep(
        self, recording, *_
    ):
        self._enable('call-logs', 'recordings')

        self._purge(730)

        assert_that(self.filesystem.path_exists('/tmp/1'))
        assert_that(
            self.session.get(Recording, recording['uuid']),
            has_properties(path='/tmp/1', call_log_id=1),
        )

    @call_log(**{'id': 1}, date=_days_ago(40))
    @recording(call_log_id=1, path='/tmp/1', start_time=_days_ago(40))
    @file_('/tmp/1', service_name='purge-db')
    def test_recording_without_own_retention_follows_shorter_days_to_keep(
        self, recording, *_
    ):
        config = self.dao.config.find_or_create()
        config.retention_recording_days = 180
        self.dao.config.update(config)
        self._enable('call-logs', 'recordings')

        self._purge(30)

        assert_that(self.session.query(CallLog).all(), has_length(0))
        assert_that(self.session.get(Recording, recording['uuid']), none())
        assert_that(not self.filesystem.path_exists('/tmp/1'))
