# Copyright 2021-2026 The Wazo Authors  (see the AUTHORS file)
# SPDX-License-Identifier: GPL-3.0-or-later

import uuid
from datetime import datetime as dt
from datetime import timezone

from hamcrest import assert_that, contains_inanyorder, has_properties
from wazo_test_helpers import until

from .helpers.base import RawCelIntegrationTest, raw_cels
from .helpers.wait_strategy import CallLogdEverythingUpWaitStrategy


class TestRecordingGeneration(RawCelIntegrationTest):
    asset = 'base'
    wait_strategy = CallLogdEverythingUpWaitStrategy()

    def _get_last_call_log_generated(self):
        with self.database.queries() as queries:

            def call_log_generated():
                return queries.find_last_call_log() is not None

            until.true(call_log_generated, tries=5)
            return queries.find_last_call_log().id

    def _assert_last_recordings_match(self, linkedid, *expected):
        with self.no_recordings(), self.no_call_logs():
            self.bus.send_linkedid_end(linkedid)
            call_log_id = self._get_last_call_log_generated()

            with self.database.queries() as queries:
                recordings = queries.find_all_recordings(call_log_id=call_log_id)
                assert_that(recordings, contains_inanyorder(*expected))

    @raw_cels(
        '''\
eventtype        | eventtime              | channame            | uniqueid      | linkedid     | extra
-----------------+------------------------+---------------------+---------------+--------------+---------------------------------------------------------------
CHAN_START       | 2021-01-01 00:00:00.01 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
APP_START        | 2021-01-01 00:00:00.02 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
CHAN_START       | 2021-01-01 00:00:00.03 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
MIXMONITOR_START | 2021-01-01 00:00:00.04 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 | {"filename":"/var/lib/wazo/sounds/tenants/54eb71f8-1f4b-4ae4-8730-638062fbe521/monitor/aaf26cdf-7e59-4630-b703-9c0bfb7c158c.wav","mixmonitor_id":"0x000000000001"}
ANSWER           | 2021-01-01 00:00:00.05 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
ANSWER           | 2021-01-01 00:00:00.06 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
BRIDGE_ENTER     | 2021-01-01 00:00:00.07 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
BRIDGE_ENTER     | 2021-01-01 00:00:00.08 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
MIXMONITOR_STOP  | 2021-01-01 00:00:00.09 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 | {"mixmonitor_id":"0x000000000001"}
BRIDGE_EXIT      | 2021-01-01 00:00:00.10 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
HANGUP           | 2021-01-01 00:00:00.11 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
CHAN_END         | 2021-01-01 00:00:00.12 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
BRIDGE_EXIT      | 2021-01-01 00:00:00.13 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
HANGUP           | 2021-01-01 00:00:00.14 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
CHAN_END         | 2021-01-01 00:00:00.15 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
LINKEDID_END     | 2021-01-01 00:00:00.16 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
    '''
    )
    def test_simple_mixmonitor(self):
        self._assert_last_recordings_match(
            '1000000000.1',
            has_properties(
                start_time=dt.fromisoformat('2021-01-01 00:00:00.040000+00:00'),
                end_time=dt.fromisoformat('2021-01-01 00:00:00.090000+00:00'),
                path='/var/lib/wazo/sounds/tenants/54eb71f8-1f4b-4ae4-8730-638062fbe521/monitor/aaf26cdf-7e59-4630-b703-9c0bfb7c158c.wav',
                uuid=uuid.UUID('aaf26cdf-7e59-4630-b703-9c0bfb7c158c'),
            ),
        )

    @raw_cels(
        '''\
eventtype        | eventtime              | channame            | uniqueid      | linkedid     | extra
-----------------+------------------------+---------------------+---------------+--------------+---------------------------------------------------------------
CHAN_START       | 2021-01-01 00:00:00.01 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
APP_START        | 2021-01-01 00:00:00.02 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
CHAN_START       | 2021-01-01 00:00:00.03 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
MIXMONITOR_START | 2021-01-01 00:00:00.04 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 | {"filename":"/var/lib/wazo/sounds/tenants/54eb71f8-1f4b-4ae4-8730-638062fbe521/monitor/aaf26cdf-7e59-4630-b703-9c0bfb7c158c.wav","mixmonitor_id":"0x000000000001"}
MIXMONITOR_STOP  | 2021-01-01 00:00:00.09 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 | {"mixmonitor_id":"0x000000000001"}
HANGUP           | 2021-01-01 00:00:00.11 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
CHAN_END         | 2021-01-01 00:00:00.12 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
HANGUP           | 2021-01-01 00:00:00.14 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
CHAN_END         | 2021-01-01 00:00:00.15 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
LINKEDID_END     | 2021-01-01 00:00:00.16 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
    '''
    )
    def test_mixmonitor_on_unanswered_call_produces_no_recording(self):
        self._assert_last_recordings_match('1000000000.1')

    @raw_cels(
        '''\
eventtype        | eventtime              | channame            | uniqueid      | linkedid     | extra
-----------------+------------------------+---------------------+---------------+--------------+-------
CHAN_START       | 2021-01-01 00:00:00.01 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
APP_START        | 2021-01-01 00:00:00.02 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
CHAN_START       | 2021-01-01 00:00:00.03 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
MIXMONITOR_START | 2021-01-01 00:00:00.04 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
ANSWER           | 2021-01-01 00:00:00.05 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
ANSWER           | 2021-01-01 00:00:00.06 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
BRIDGE_ENTER     | 2021-01-01 00:00:00.07 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
BRIDGE_ENTER     | 2021-01-01 00:00:00.08 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
MIXMONITOR_STOP  | 2021-01-01 00:00:00.09 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
BRIDGE_EXIT      | 2021-01-01 00:00:00.10 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
HANGUP           | 2021-01-01 00:00:00.11 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
CHAN_END         | 2021-01-01 00:00:00.12 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
BRIDGE_EXIT      | 2021-01-01 00:00:00.13 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
HANGUP           | 2021-01-01 00:00:00.14 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
CHAN_END         | 2021-01-01 00:00:00.15 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
LINKEDID_END     | 2021-01-01 00:00:00.16 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
    '''
    )
    def test_missing_mixmonitor_extra(self):
        self._assert_last_recordings_match('1000000000.1')

    @raw_cels(
        '''\
eventtype        | eventtime              | channame            | uniqueid      | linkedid     | extra
-----------------+------------------------+---------------------+---------------+--------------+---------------------------------------------------------------
CHAN_START       | 2021-01-01 00:00:00.01 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
MIXMONITOR_START | 2021-01-01 00:00:00.02 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 | {"filename":"/tmp/foobar1.wav","mixmonitor_id":"0x000000000001"}
APP_START        | 2021-01-01 00:00:00.03 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
CHAN_START       | 2021-01-01 00:00:00.04 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
MIXMONITOR_START | 2021-01-01 00:00:00.05 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 | {"filename":"/tmp/foobar2.wav","mixmonitor_id":"0x000000000002"}
ANSWER           | 2021-01-01 00:00:00.06 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
ANSWER           | 2021-01-01 00:00:00.07 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
BRIDGE_ENTER     | 2021-01-01 00:00:00.08 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
BRIDGE_ENTER     | 2021-01-01 00:00:00.09 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
BRIDGE_EXIT      | 2021-01-01 00:00:00.10 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
HANGUP           | 2021-01-01 00:00:00.11 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
CHAN_END         | 2021-01-01 00:00:00.12 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
BRIDGE_EXIT      | 2021-01-01 00:00:00.13 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
HANGUP           | 2021-01-01 00:00:00.14 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
CHAN_END         | 2021-01-01 00:00:00.15 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
LINKEDID_END     | 2021-01-01 00:00:00.16 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
    '''
    )
    def test_missing_mixmonitor_stop(self):
        self._assert_last_recordings_match(
            '1000000000.1',
            has_properties(
                start_time=dt.fromisoformat('2021-01-01 00:00:00.020000+00:00'),
                end_time=dt.fromisoformat('2021-01-01 00:00:00.150000+00:00'),
                path='/tmp/foobar1.wav',
            ),
            has_properties(
                start_time=dt.fromisoformat('2021-01-01 00:00:00.050000+00:00'),
                end_time=dt.fromisoformat('2021-01-01 00:00:00.120000+00:00'),
                path='/tmp/foobar2.wav',
            ),
        )

    @raw_cels(
        '''\
eventtype        | eventtime              | channame            | uniqueid      | linkedid     | extra
-----------------+------------------------+---------------------+---------------+--------------+---------------------------------------------------------------
CHAN_START       | 2021-01-01 00:00:00.01 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
MIXMONITOR_START | 2021-01-01 00:00:00.02 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 | {"filename":"/tmp/foobar1.wav","mixmonitor_id":"0x000000000001"}
APP_START        | 2021-01-01 00:00:00.03 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
CHAN_START       | 2021-01-01 00:00:00.04 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
MIXMONITOR_START | 2021-01-01 00:00:00.05 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 | {"filename":"/tmp/foobar2.wav","mixmonitor_id":"0x000000000002"}
ANSWER           | 2021-01-01 00:00:00.06 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
ANSWER           | 2021-01-01 00:00:00.07 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
BRIDGE_ENTER     | 2021-01-01 00:00:00.08 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
BRIDGE_ENTER     | 2021-01-01 00:00:00.09 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
MIXMONITOR_STOP  | 2021-01-01 00:00:00.10 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 | {"mixmonitor_id":"0x000000000001"}
MIXMONITOR_STOP  | 2021-01-01 00:00:00.11 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 | {"mixmonitor_id":"0x000000000002"}
BRIDGE_EXIT      | 2021-01-01 00:00:00.12 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
HANGUP           | 2021-01-01 00:00:00.13 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
CHAN_END         | 2021-01-01 00:00:00.14 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
BRIDGE_EXIT      | 2021-01-01 00:00:00.15 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
HANGUP           | 2021-01-01 00:00:00.16 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
CHAN_END         | 2021-01-01 00:00:00.17 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
LINKEDID_END     | 2021-01-01 00:00:00.18 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
    '''
    )
    def test_multiple_mixmonitors(self):
        self._assert_last_recordings_match(
            '1000000000.1',
            has_properties(
                start_time=dt.fromisoformat('2021-01-01 00:00:00.020000+00:00'),
                end_time=dt.fromisoformat('2021-01-01 00:00:00.100000+00:00'),
                path='/tmp/foobar1.wav',
            ),
            has_properties(
                start_time=dt.fromisoformat('2021-01-01 00:00:00.050000+00:00'),
                end_time=dt.fromisoformat('2021-01-01 00:00:00.110000+00:00'),
                path='/tmp/foobar2.wav',
            ),
        )

    @raw_cels(
        '''\
    eventtype     |           eventtime           |     cid_name      | cid_num |                exten                 |     context     |                               channame                                |   uniqueid   |   linkedid   |                                                        appdata                                                        |                                                                               extra
------------------+-------------------------------+-------------------+---------+--------------------------------------+-----------------+-----------------------------------------------------------------------+--------------+--------------+-----------------------------------------------------------------------------------------------------------------------+--------------------------------------------------------------------------------------------------------------------------------------------------------------------
 CHAN_START       | 2022-07-04 09:18:59.712195-04 |                   |         | def42192-837a-41e0-aa4e-86390e46eb17 | usersharedlines | Local/def42192-837a-41e0-aa4e-86390e46eb17@usersharedlines-00000000;1 | 1656940739.0 | 1656940739.0 |                                                                                                                       |
 CHAN_START       | 2022-07-04 09:18:59.712302-04 |                   |         | def42192-837a-41e0-aa4e-86390e46eb17 | usersharedlines | Local/def42192-837a-41e0-aa4e-86390e46eb17@usersharedlines-00000000;2 | 1656940739.1 | 1656940739.0 |                                                                                                                       |
 APP_START        | 2022-07-04 09:18:59.761707-04 | 1015              | 1015    | def42192-837a-41e0-aa4e-86390e46eb17 | usersharedlines | Local/def42192-837a-41e0-aa4e-86390e46eb17@usersharedlines-00000000;2 | 1656940739.1 | 1656940739.0 | PJSIP/XFGkT4NB/sip:XFGkT4NB@10.37.0.236:1036                                                                          |
 CHAN_START       | 2022-07-04 09:18:59.76362-04  | Anastasia Romanov | 1011    | s                                    | inside          | PJSIP/XFGkT4NB-00000000                                               | 1656940739.2 | 1656940739.0 |                                                                                                                       |
 ANSWER           | 2022-07-04 09:19:01.815884-04 | Anastasia Romanov | 1011    | def42192-837a-41e0-aa4e-86390e46eb17 | inside          | PJSIP/XFGkT4NB-00000000                                               | 1656940739.2 | 1656940739.0 | (Outgoing Line)                                                                                                       |
 ANSWER           | 2022-07-04 09:19:01.817116-04 | 1015              | 1015    | def42192-837a-41e0-aa4e-86390e46eb17 | usersharedlines | Local/def42192-837a-41e0-aa4e-86390e46eb17@usersharedlines-00000000;2 | 1656940739.1 | 1656940739.0 | PJSIP/XFGkT4NB/sip:XFGkT4NB@10.37.0.236:1036                                                                          |
 ANSWER           | 2022-07-04 09:19:01.818349-04 | Anastasia Romanov | 1011    | def42192-837a-41e0-aa4e-86390e46eb17 | usersharedlines | Local/def42192-837a-41e0-aa4e-86390e46eb17@usersharedlines-00000000;1 | 1656940739.0 | 1656940739.0 | (Outgoing Line)                                                                                                       |
 BRIDGE_ENTER     | 2022-07-04 09:19:01.837098-04 | Anastasia Romanov | 1011    |                                      | inside          | PJSIP/XFGkT4NB-00000000                                               | 1656940739.2 | 1656940739.0 | (Outgoing Line)                                                                                                       | {"bridge_id":"14b1a919-1062-490a-b80c-9795a35d70ee","bridge_technology":"simple_bridge"}
 BRIDGE_ENTER     | 2022-07-04 09:19:01.85154-04  | 1015              | 1015    | def42192-837a-41e0-aa4e-86390e46eb17 | usersharedlines | Local/def42192-837a-41e0-aa4e-86390e46eb17@usersharedlines-00000000;2 | 1656940739.1 | 1656940739.0 | PJSIP/XFGkT4NB/sip:XFGkT4NB@10.37.0.236:1036                                                                          | {"bridge_id":"14b1a919-1062-490a-b80c-9795a35d70ee","bridge_technology":"simple_bridge"}
 MIXMONITOR_START | 2022-07-04 09:19:02.984268-04 | Anastasia Romanov | 1011    | s                                    | user            | Local/def42192-837a-41e0-aa4e-86390e46eb17@usersharedlines-00000000;1 | 1656940739.0 | 1656940739.0 | /var/lib/wazo/sounds/tenants/2c34c282-433e-4bb8-8d56-fec14ff7e1e9/monitor/8976fcad-0233-4755-b28e-8e3845b0959e.wav,pP | {"filename":"/var/lib/wazo/sounds/tenants/2c34c282-433e-4bb8-8d56-fec14ff7e1e9/monitor/8976fcad-0233-4755-b28e-8e3845b0959e.wav","mixmonitor_id":"0x7f452802ebd0"}
 APP_START        | 2022-07-04 09:19:03.07498-04  | Anastasia Romanov | 1011    | s                                    | user            | Local/def42192-837a-41e0-aa4e-86390e46eb17@usersharedlines-00000000;1 | 1656940739.0 | 1656940739.0 | PJSIP/VRi5c6mT/sip:VRi5c6mT@10.37.0.235:5060,30,b(wazo-pre-dial-hooks^s^1)                                            |
 CHAN_START       | 2022-07-04 09:19:03.076867-04 | Olga Romanov      | 1015    | s                                    | inside          | PJSIP/VRi5c6mT-00000001                                               | 1656940743.3 | 1656940739.0 |                                                                                                                       |
 ANSWER           | 2022-07-04 09:19:04.710762-04 | Olga Romanov      | 1015    | s                                    | inside          | PJSIP/VRi5c6mT-00000001                                               | 1656940743.3 | 1656940739.0 | (Outgoing Line)                                                                                                       |
 BRIDGE_ENTER     | 2022-07-04 09:19:04.713051-04 | Olga Romanov      | 1015    |                                      | inside          | PJSIP/VRi5c6mT-00000001                                               | 1656940743.3 | 1656940739.0 | (Outgoing Line)                                                                                                       | {"bridge_id":"30c6fad1-e053-4f52-8c97-771313a45980","bridge_technology":"simple_bridge"}
 BRIDGE_ENTER     | 2022-07-04 09:19:04.71501-04  | Anastasia Romanov | 1011    | s                                    | user            | Local/def42192-837a-41e0-aa4e-86390e46eb17@usersharedlines-00000000;1 | 1656940739.0 | 1656940739.0 | PJSIP/VRi5c6mT/sip:VRi5c6mT@10.37.0.235:5060,30,b(wazo-pre-dial-hooks^s^1)                                            | {"bridge_id":"30c6fad1-e053-4f52-8c97-771313a45980","bridge_technology":"simple_bridge"}
 BRIDGE_EXIT      | 2022-07-04 09:19:15.108608-04 | Olga Romanov      | 1015    |                                      | inside          | PJSIP/VRi5c6mT-00000001                                               | 1656940743.3 | 1656940739.0 | (Outgoing Line)                                                                                                       | {"bridge_id":"30c6fad1-e053-4f52-8c97-771313a45980","bridge_technology":"simple_bridge"}
 BRIDGE_EXIT      | 2022-07-04 09:19:15.111585-04 | Anastasia Romanov | 1011    | s                                    | user            | Local/def42192-837a-41e0-aa4e-86390e46eb17@usersharedlines-00000000;1 | 1656940739.0 | 1656940739.0 | PJSIP/VRi5c6mT/sip:VRi5c6mT@10.37.0.235:5060,30,b(wazo-pre-dial-hooks^s^1)                                            | {"bridge_id":"30c6fad1-e053-4f52-8c97-771313a45980","bridge_technology":"simple_bridge"}
 HANGUP           | 2022-07-04 09:19:15.112995-04 | Olga Romanov      | 1015    |                                      | inside          | PJSIP/VRi5c6mT-00000001                                               | 1656940743.3 | 1656940739.0 | (Outgoing Line)                                                                                                       | {"hangupcause":16,"hangupsource":"PJSIP/VRi5c6mT-00000001","dialstatus":""}
 CHAN_END         | 2022-07-04 09:19:15.112995-04 | Olga Romanov      | 1015    |                                      | inside          | PJSIP/VRi5c6mT-00000001                                               | 1656940743.3 | 1656940739.0 | (Outgoing Line)                                                                                                       |
 BRIDGE_EXIT      | 2022-07-04 09:19:15.118467-04 | Olga Romanov      | 1015    | def42192-837a-41e0-aa4e-86390e46eb17 | usersharedlines | Local/def42192-837a-41e0-aa4e-86390e46eb17@usersharedlines-00000000;2 | 1656940739.1 | 1656940739.0 | PJSIP/XFGkT4NB/sip:XFGkT4NB@10.37.0.236:1036                                                                          | {"bridge_id":"14b1a919-1062-490a-b80c-9795a35d70ee","bridge_technology":"simple_bridge"}
 HANGUP           | 2022-07-04 09:19:15.119501-04 | Olga Romanov      | 1015    | def42192-837a-41e0-aa4e-86390e46eb17 | usersharedlines | Local/def42192-837a-41e0-aa4e-86390e46eb17@usersharedlines-00000000;2 | 1656940739.1 | 1656940739.0 |                                                                                                                       | {"hangupcause":16,"hangupsource":"","dialstatus":"ANSWER"}
 CHAN_END         | 2022-07-04 09:19:15.119501-04 | Olga Romanov      | 1015    | def42192-837a-41e0-aa4e-86390e46eb17 | usersharedlines | Local/def42192-837a-41e0-aa4e-86390e46eb17@usersharedlines-00000000;2 | 1656940739.1 | 1656940739.0 |                                                                                                                       |
 BRIDGE_EXIT      | 2022-07-04 09:19:15.121665-04 | Anastasia Romanov | 1011    |                                      | inside          | PJSIP/XFGkT4NB-00000000                                               | 1656940739.2 | 1656940739.0 | (Outgoing Line)                                                                                                       | {"bridge_id":"14b1a919-1062-490a-b80c-9795a35d70ee","bridge_technology":"simple_bridge"}
 HANGUP           | 2022-07-04 09:19:15.1249-04   | Anastasia Romanov | 1011    |                                      | inside          | PJSIP/XFGkT4NB-00000000                                               | 1656940739.2 | 1656940739.0 | (Outgoing Line)                                                                                                       | {"hangupcause":16,"hangupsource":"","dialstatus":""}
 CHAN_END         | 2022-07-04 09:19:15.1249-04   | Anastasia Romanov | 1011    |                                      | inside          | PJSIP/XFGkT4NB-00000000                                               | 1656940739.2 | 1656940739.0 | (Outgoing Line)                                                                                                       |
 HANGUP           | 2022-07-04 09:19:15.129565-04 | Anastasia Romanov | 1011    | s                                    | user            | Local/def42192-837a-41e0-aa4e-86390e46eb17@usersharedlines-00000000;1 | 1656940739.0 | 1656940739.0 | (Outgoing Line)                                                                                                       | {"hangupcause":16,"hangupsource":"PJSIP/VRi5c6mT-00000001","dialstatus":"ANSWER"}
 CHAN_END         | 2022-07-04 09:19:15.129565-04 | Anastasia Romanov | 1011    | s                                    | user            | Local/def42192-837a-41e0-aa4e-86390e46eb17@usersharedlines-00000000;1 | 1656940739.0 | 1656940739.0 | (Outgoing Line)                                                                                                       |
 LINKEDID_END     | 2022-07-04 09:19:15.129565-04 | Anastasia Romanov | 1011    | s                                    | user            | Local/def42192-837a-41e0-aa4e-86390e46eb17@usersharedlines-00000000;1 | 1656940739.0 | 1656940739.0 | (Outgoing Line)                                                                                                       |

        '''
    )
    def test_recorded_originate(self):
        self._assert_last_recordings_match(
            '1656940739.0',
            has_properties(
                start_time=dt.fromisoformat('2022-07-04 13:19:02.984268+00:00'),
                end_time=dt.fromisoformat('2022-07-04 13:19:15.124900+00:00'),
                path='/var/lib/wazo/sounds/tenants/2c34c282-433e-4bb8-8d56-fec14ff7e1e9/monitor/8976fcad-0233-4755-b28e-8e3845b0959e.wav',
            ),
        )

    @raw_cels(
        '''\
        id  |   uniqueid    |   linkedid    |    eventtype     |           eventtime           | cid_name    | cid_num | cid_ani | cid_dnid | exten  |          context           |        channame         | appname  |                    appdata                    |          peer           |                                                                               extra                                                                                |
        -----+---------------+---------------+------------------+-------------------------------+-------------+---------+---------+----------+--------+----------------------------+-------------------------+----------+-----------------------------------------------+-------------------------+--------------------------------------------------------------------------------------------------------------------------------------------------------------------+
        3883 | 1685545870.86 | 1685545870.86 | CHAN_START       | 2023-05-31 15:11:10.059877+00 | caller      | 8000    |         |          | 9201   | default-key-4wfgx-internal | PJSIP/IbyHHGIK-00000054 |          |                                               |                         |                                                                                                                                                                    |
        3884 | 1685545870.86 | 1685545870.86 | ANSWER           | 2023-05-31 15:11:10.297642+00 | caller      | 8000    | 8000    | 9201     | pickup | xivo-pickup                | PJSIP/IbyHHGIK-00000054 | Answer   |                                               |                         |                                                                                                                                                                    |
        3885 | 1685545870.86 | 1685545870.86 | APP_START        | 2023-05-31 15:11:11.552751+00 | caller      | 8000    | 8000    | 9201     | s      | queue                      | PJSIP/IbyHHGIK-00000054 | Queue    | wazo--23615969,iC,,,,,,wazo-queue-answered,,, |                         |                                                                                                                                                                    |
        3886 | 1685545871.87 | 1685545870.86 | CHAN_START       | 2023-05-31 15:11:11.559596+00 | agent       | 8001    |         |          | s      | default-key-4wfgx-internal | PJSIP/9EYlfTvB-00000055 |          |                                               |                         |                                                                                                                                                                    |
        3887 | 1685545873.88 | 1685545873.88 | CHAN_START       | 2023-05-31 15:11:13.456667+00 | interceptor | 8002    |         |          | *88001 | default-key-4wfgx-internal | PJSIP/rNXlGVeY-00000056 |          |                                               |                         |                                                                                                                                                                    |
        3888 | 1685545873.88 | 1685545873.88 | ANSWER           | 2023-05-31 15:11:13.462066+00 | interceptor | 8002    | 8002    | *88001   | *88001 | default-key-4wfgx-internal | PJSIP/rNXlGVeY-00000056 | Pickup   | 8001%default-key-4wfgx-internal@PICKUPMARK    |                         |                                                                                                                                                                    |
        3889 | 1685545871.87 | 1685545870.86 | HANGUP           | 2023-05-31 15:11:13.634951+00 | agent       | 8001    | 8001    |          | *88001 | default-key-4wfgx-internal | PJSIP/9EYlfTvB-00000055 |          |                                               |                         | {"hangupcause":26,"hangupsource":"","dialstatus":""}                                                                                                               |
        3890 | 1685545871.87 | 1685545870.86 | CHAN_END         | 2023-05-31 15:11:13.634951+00 | agent       | 8001    | 8001    |          | *88001 | default-key-4wfgx-internal | PJSIP/9EYlfTvB-00000055 |          |                                               |                         |                                                                                                                                                                    |
        3891 | 1685545873.88 | 1685545873.88 | MIXMONITOR_START | 2023-05-31 15:11:14.186494+00 | interceptor | 8002    | 8002    | *88001   | s      | wazo-queue-answered        | PJSIP/rNXlGVeY-00000056 | AGI      | agi://localhost/queue_answered_call           |                         | {"filename":"/var/lib/wazo/sounds/tenants/54eb71f8-1f4b-4ae4-8730-638062fbe521/monitor/aaf26cdf-7e59-4630-b703-9c0bfb7c158b.wav","mixmonitor_id":"0x55e4f08a65e0"} |
        3892 | 1685545873.88 | 1685545873.88 | BRIDGE_ENTER     | 2023-05-31 15:11:14.247889+00 | interceptor | 8002    | 8002    | *88001   | s      | default-key-4wfgx-internal | PJSIP/rNXlGVeY-00000056 | AppQueue | (Outgoing Line)                               |                         | {"bridge_id":"a7df78df-33e8-4183-9b03-350bc3eb4483","bridge_technology":"simple_bridge"}                                                                           |
        3893 | 1685545873.88 | 1685545873.88 | LINKEDID_END     | 2023-05-31 15:11:14.248971+00 | interceptor | 8002    | 8002    | *88001   | s      | default-key-4wfgx-internal | PJSIP/rNXlGVeY-00000056 | AppQueue | (Outgoing Line)                               |                         |                                                                                                                                                                    |
        3894 | 1685545870.86 | 1685545870.86 | BRIDGE_ENTER     | 2023-05-31 15:11:14.248989+00 | caller      | 8000    | 8000    | 9201     | s      | queue                      | PJSIP/IbyHHGIK-00000054 | Queue    | wazo--23615969,iC,,,,,,wazo-queue-answered,,, | PJSIP/rNXlGVeY-00000056 | {"bridge_id":"a7df78df-33e8-4183-9b03-350bc3eb4483","bridge_technology":"simple_bridge"}                                                                           |
        3895 | 1685545873.88 | 1685545870.86 | BRIDGE_EXIT      | 2023-05-31 15:11:43.746874+00 | interceptor | 8002    | 8002    | *88001   | s      | default-key-4wfgx-internal | PJSIP/rNXlGVeY-00000056 | AppQueue | (Outgoing Line)                               | PJSIP/IbyHHGIK-00000054 | {"bridge_id":"a7df78df-33e8-4183-9b03-350bc3eb4483","bridge_technology":"simple_bridge"}                                                                           |
        3896 | 1685545870.86 | 1685545870.86 | BRIDGE_EXIT      | 2023-05-31 15:11:43.750836+00 | caller      | 8000    | 8000    | 9201     | s      | queue                      | PJSIP/IbyHHGIK-00000054 | Queue    | wazo--23615969,iC,,,,,,wazo-queue-answered,,, |                         | {"bridge_id":"a7df78df-33e8-4183-9b03-350bc3eb4483","bridge_technology":"simple_bridge"}                                                                           |
        3897 | 1685545873.88 | 1685545870.86 | HANGUP           | 2023-05-31 15:11:43.75487+00  | interceptor | 8002    | 8002    | *88001   | s      | default-key-4wfgx-internal | PJSIP/rNXlGVeY-00000056 | AppQueue | (Outgoing Line)                               |                         | {"hangupcause":26,"hangupsource":"PJSIP/rNXlGVeY-00000056","dialstatus":""}                                                                                        |
        3898 | 1685545873.88 | 1685545870.86 | CHAN_END         | 2023-05-31 15:11:43.75487+00  | interceptor | 8002    | 8002    | *88001   | s      | default-key-4wfgx-internal | PJSIP/rNXlGVeY-00000056 | AppQueue | (Outgoing Line)                               |                         |                                                                                                                                                                    |
        3899 | 1685545870.86 | 1685545870.86 | HANGUP           | 2023-05-31 15:11:43.762012+00 | caller      | 8000    | 8000    | 9201     | s      | queue                      | PJSIP/IbyHHGIK-00000054 |          |                                               |                         | {"hangupcause":26,"hangupsource":"PJSIP/rNXlGVeY-00000056","dialstatus":""}                                                                                        |
        3900 | 1685545870.86 | 1685545870.86 | CHAN_END         | 2023-05-31 15:11:43.762012+00 | caller      | 8000    | 8000    | 9201     | s      | queue                      | PJSIP/IbyHHGIK-00000054 |          |                                               |                         |                                                                                                                                                                    |
        3901 | 1685545870.86 | 1685545870.86 | LINKEDID_END     | 2023-05-31 15:11:43.762012+00 | caller      | 8000    | 8000    | 9201     | s      | queue                      | PJSIP/IbyHHGIK-00000054 |          |                                               |                         |                                                                                                                                                                    |
        '''
    )
    def test_recording_from_interception(self):
        self._assert_last_recordings_match(
            '1685545870.86',
            has_properties(
                start_time=dt.strptime(
                    '2023-05-31 15:11:14.186494', '%Y-%m-%d %H:%M:%S.%f'
                ).replace(tzinfo=timezone.utc),
                end_time=dt.strptime(
                    '2023-05-31 15:11:43.75487', '%Y-%m-%d %H:%M:%S.%f'
                ).replace(tzinfo=timezone.utc),
                path='/var/lib/wazo/sounds/tenants/54eb71f8-1f4b-4ae4-8730-638062fbe521/monitor/aaf26cdf-7e59-4630-b703-9c0bfb7c158b.wav',
            ),
        )

    @raw_cels(
        '''\
         eventtype         |           eventtime           |        channame         |   uniqueid   |   linkedid   |                                                                               extra
---------------------------+-------------------------------+-------------------------+--------------+--------------+--------------------------------------------------------------------------------------------------------------------------------------------------------------------
 CHAN_START                | 2025-02-03 15:03:32.767382-05 | PJSIP/o6k761rn-00000006 | 1738613012.6 | 1738613012.6 |
 WAZO_CALL_LOG_DESTINATION | 2025-02-03 15:03:33.609642-05 | PJSIP/o6k761rn-00000006 | 1738613012.6 | 1738613012.6 | {"extra":"type: user,uuid: f6cb32d4-3364-424a-a7b2-d09c7df891ff,name: Paul Telephone"}
 APP_START                 | 2025-02-03 15:03:33.650214-05 | PJSIP/o6k761rn-00000006 | 1738613012.6 | 1738613012.6 |
 CHAN_START                | 2025-02-03 15:03:33.650788-05 | PJSIP/w6hpvj79-00000007 | 1738613013.7 | 1738613012.6 |
 ANSWER                    | 2025-02-03 15:03:34.288465-05 | PJSIP/w6hpvj79-00000007 | 1738613013.7 | 1738613012.6 |
 ANSWER                    | 2025-02-03 15:03:34.290543-05 | PJSIP/o6k761rn-00000006 | 1738613012.6 | 1738613012.6 |
 BRIDGE_ENTER              | 2025-02-03 15:03:34.29341-05  | PJSIP/w6hpvj79-00000007 | 1738613013.7 | 1738613012.6 | {"bridge_id":"474e49e9-20d1-4e85-b0d4-9ac764cec932","bridge_technology":"simple_bridge"}
 BRIDGE_ENTER              | 2025-02-03 15:03:34.29406-05  | PJSIP/o6k761rn-00000006 | 1738613012.6 | 1738613012.6 | {"bridge_id":"474e49e9-20d1-4e85-b0d4-9ac764cec932","bridge_technology":"simple_bridge"}
 MIXMONITOR_START          | 2025-02-03 15:03:38.173476-05 | PJSIP/w6hpvj79-00000007 | 1738613013.7 | 1738613012.6 | {"filename":"/var/lib/wazo/sounds/tenants/bebbeda2-ab4a-43af-a5e8-ab859ed2f40b/monitor/01fec193-2562-43f3-8150-794821cab101.wav","mixmonitor_id":"0x55e2de861b80"}
 MIXMONITOR_STOP           | 2025-02-03 15:03:39.275808-05 | PJSIP/w6hpvj79-00000007 | 1738613013.7 | 1738613012.6 | {"mixmonitor_id":"0x55e2de861b80"}
 MIXMONITOR_START          | 2025-02-03 15:03:43.259039-05 | PJSIP/w6hpvj79-00000007 | 1738613013.7 | 1738613012.6 | {"filename":"/var/lib/wazo/sounds/tenants/bebbeda2-ab4a-43af-a5e8-ab859ed2f40b/monitor/01fec193-2562-43f3-8150-794821cab101.wav","mixmonitor_id":"0x55e2de81ae70"}
 MIXMONITOR_STOP           | 2025-02-03 15:03:45.236598-05 | PJSIP/w6hpvj79-00000007 | 1738613013.7 | 1738613012.6 | {"mixmonitor_id":"0x55e2de81ae70"}
 MIXMONITOR_START          | 2025-02-03 15:03:48.725291-05 | PJSIP/w6hpvj79-00000007 | 1738613013.7 | 1738613012.6 | {"filename":"/var/lib/wazo/sounds/tenants/bebbeda2-ab4a-43af-a5e8-ab859ed2f40b/monitor/01fec193-2562-43f3-8150-794821cab101.wav","mixmonitor_id":"0x55e2de7de160"}
 MIXMONITOR_STOP           | 2025-02-03 15:03:50.656679-05 | PJSIP/w6hpvj79-00000007 | 1738613013.7 | 1738613012.6 | {"mixmonitor_id":"0x55e2de7de160"}
 BRIDGE_EXIT               | 2025-02-03 15:03:54.043383-05 | PJSIP/w6hpvj79-00000007 | 1738613013.7 | 1738613012.6 | {"bridge_id":"474e49e9-20d1-4e85-b0d4-9ac764cec932","bridge_technology":"simple_bridge"}
 CHAN_END                  | 2025-02-03 15:03:54.048109-05 | PJSIP/w6hpvj79-00000007 | 1738613013.7 | 1738613012.6 |
 HANGUP                    | 2025-02-03 15:03:54.048109-05 | PJSIP/w6hpvj79-00000007 | 1738613013.7 | 1738613012.6 | {"hangupcause":16,"hangupsource":"PJSIP/w6hpvj79-00000007","dialstatus":""}
 BRIDGE_EXIT               | 2025-02-03 15:03:54.04878-05  | PJSIP/o6k761rn-00000006 | 1738613012.6 | 1738613012.6 | {"bridge_id":"474e49e9-20d1-4e85-b0d4-9ac764cec932","bridge_technology":"simple_bridge"}
 LINKEDID_END              | 2025-02-03 15:03:54.054537-05 | PJSIP/o6k761rn-00000006 | 1738613012.6 | 1738613012.6 |
 HANGUP                    | 2025-02-03 15:03:54.054537-05 | PJSIP/o6k761rn-00000006 | 1738613012.6 | 1738613012.6 | {"hangupcause":16,"hangupsource":"PJSIP/w6hpvj79-00000007","dialstatus":"ANSWER"}
 CHAN_END                  | 2025-02-03 15:03:54.054537-05 | PJSIP/o6k761rn-00000006 | 1738613012.6 | 1738613012.6 |
        '''
    )
    def test_recording_pause_resume(self):
        self._assert_last_recordings_match(
            '1738613012.6',
            has_properties(
                start_time=dt.fromisoformat('2025-02-03 20:03:38.173476+00:00'),
                end_time=dt.fromisoformat('2025-02-03 20:03:50.656679+00:00'),
                path='/var/lib/wazo/sounds/tenants/bebbeda2-ab4a-43af-a5e8-ab859ed2f40b/monitor/01fec193-2562-43f3-8150-794821cab101.wav',
            ),
        )

    @raw_cels(
        '''\
         eventtype         |           eventtime           |        channame         |   uniqueid   |   linkedid   |                                                                               extra
---------------------------+-------------------------------+-------------------------+--------------+--------------+--------------------------------------------------------------------------------------------------------------------------------------------------------------------
 CHAN_START                | 2025-02-03 15:03:32.767382-05 | PJSIP/o6k761rn-00000006 | 1738613019.6 | 1738613019.6 |
 WAZO_CALL_LOG_DESTINATION | 2025-02-03 15:03:33.609642-05 | PJSIP/o6k761rn-00000006 | 1738613019.6 | 1738613019.6 | {"extra":"type: user,uuid: f6cb32d4-3364-424a-a7b2-d09c7df891ff,name: Paul Telephone"}
 APP_START                 | 2025-02-03 15:03:33.650214-05 | PJSIP/o6k761rn-00000006 | 1738613019.6 | 1738613019.6 |
 CHAN_START                | 2025-02-03 15:03:33.650788-05 | PJSIP/w6hpvj79-00000007 | 1738613019.7 | 1738613019.6 |
 ANSWER                    | 2025-02-03 15:03:34.288465-05 | PJSIP/w6hpvj79-00000007 | 1738613019.7 | 1738613019.6 |
 ANSWER                    | 2025-02-03 15:03:34.290543-05 | PJSIP/o6k761rn-00000006 | 1738613019.6 | 1738613019.6 |
 BRIDGE_ENTER              | 2025-02-03 15:03:34.29341-05  | PJSIP/w6hpvj79-00000007 | 1738613019.7 | 1738613019.6 | {"bridge_id":"474e49e9-20d1-4e85-b0d4-9ac764cec934","bridge_technology":"simple_bridge"}
 BRIDGE_ENTER              | 2025-02-03 15:03:34.29406-05  | PJSIP/o6k761rn-00000006 | 1738613019.6 | 1738613019.6 | {"bridge_id":"474e49e9-20d1-4e85-b0d4-9ac764cec934","bridge_technology":"simple_bridge"}
 MIXMONITOR_START          | 2025-02-03 15:03:38.173477-05 | PJSIP/w6hpvj79-00000007 | 1738613019.7 | 1738613019.6 | {"filename":"/tmp/record1.wav","mixmonitor_id":"0x55e2de861b81"}
 MIXMONITOR_STOP           | 2025-02-03 15:03:39.275808-05 | PJSIP/w6hpvj79-00000007 | 1738613019.7 | 1738613019.6 | {"mixmonitor_id":"0x55e2de861b81"}
 MIXMONITOR_START          | 2025-02-03 15:03:43.259039-05 | PJSIP/w6hpvj79-00000007 | 1738613019.7 | 1738613019.6 | {"filename":"/tmp/record1.wav","mixmonitor_id":"0x55e2de81ae71"}
 MIXMONITOR_STOP           | 2025-02-03 15:03:45.236598-05 | PJSIP/w6hpvj79-00000007 | 1738613019.7 | 1738613019.6 | {"mixmonitor_id":"0x55e2de81ae71"}
 MIXMONITOR_START          | 2025-02-03 15:03:48.725291-05 | PJSIP/w6hpvj79-00000007 | 1738613019.7 | 1738613019.6 | {"filename":"/tmp/record1.wav","mixmonitor_id":"0x55e2de7de161"}
 MIXMONITOR_STOP           | 2025-02-03 15:03:50.656680-05 | PJSIP/w6hpvj79-00000007 | 1738613019.7 | 1738613019.6 | {"mixmonitor_id":"0x55e2de7de161"}
 BRIDGE_EXIT               | 2025-02-03 15:03:54.043383-05 | PJSIP/w6hpvj79-00000007 | 1738613019.7 | 1738613019.6 | {"bridge_id":"474e49e9-20d1-4e85-b0d4-9ac764cec934","bridge_technology":"simple_bridge"}
 CHAN_END                  | 2025-02-03 15:03:54.048109-05 | PJSIP/w6hpvj79-00000007 | 1738613019.7 | 1738613019.6 |
 HANGUP                    | 2025-02-03 15:03:54.048109-05 | PJSIP/w6hpvj79-00000007 | 1738613019.7 | 1738613019.6 | {"hangupcause":16,"hangupsource":"PJSIP/w6hpvj79-00000007","dialstatus":""}
 BRIDGE_EXIT               | 2025-02-03 15:03:54.04878-05  | PJSIP/o6k761rn-00000006 | 1738613019.6 | 1738613019.6 | {"bridge_id":"474e49e9-20d1-4e85-b0d4-9ac764cec934","bridge_technology":"simple_bridge"}
 LINKEDID_END              | 2025-02-03 15:03:54.054537-05 | PJSIP/o6k761rn-00000006 | 1738613019.6 | 1738613019.6 |
 HANGUP                    | 2025-02-03 15:03:54.054537-05 | PJSIP/o6k761rn-00000006 | 1738613019.6 | 1738613019.6 | {"hangupcause":16,"hangupsource":"PJSIP/w6hpvj79-00000007","dialstatus":"ANSWER"}
 CHAN_END                  | 2025-02-03 15:03:54.054537-05 | PJSIP/o6k761rn-00000006 | 1738613019.6 | 1738613019.6 |
        '''
    )
    def test_recording_pause_resume_non_standard_filename_generated_uuid(self):
        self._assert_last_recordings_match(
            '1738613019.6',
            has_properties(
                start_time=dt.fromisoformat('2025-02-03 20:03:38.173477+00:00'),
                end_time=dt.fromisoformat('2025-02-03 20:03:50.656680+00:00'),
                path='/tmp/record1.wav',
            ),
        )

    @raw_cels(
        '''\
eventtype        | eventtime              | channame            | uniqueid      | linkedid     | extra
-----------------+------------------------+---------------------+---------------+--------------+---------------------------------------------------------------
CHAN_START       | 2026-04-03 00:00:00.01 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
APP_START        | 2026-04-03 00:00:00.02 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
CHAN_START       | 2026-04-03 00:00:00.03 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
MIXMONITOR_START | 2026-04-03 00:00:00.04 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 | {"filename":"/tmp/record.wav","mixmonitor_id":"0x000000000001"}
ANSWER           | 2026-04-03 00:00:00.05 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
BRIDGE_ENTER     | 2026-04-03 00:00:00.06 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
CHAN_START       | 2026-04-03 00:00:00.07 | SIP/mobile-00000003 | 1000000000.03 | 1000000000.1 |
HANGUP           | 2026-04-03 00:00:00.08 | SIP/mobile-00000003 | 1000000000.03 | 1000000000.1 |
CHAN_END         | 2026-04-03 00:00:00.08 | SIP/mobile-00000003 | 1000000000.03 | 1000000000.1 |
BRIDGE_EXIT      | 2026-04-03 00:00:00.10 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
HANGUP           | 2026-04-03 00:00:00.11 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
CHAN_END         | 2026-04-03 00:00:00.12 | SIP/bbbbbb-00000002 | 1000000000.02 | 1000000000.1 |
BRIDGE_EXIT      | 2026-04-03 00:00:00.13 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
HANGUP           | 2026-04-03 00:00:00.14 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
CHAN_END         | 2026-04-03 00:00:00.15 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
LINKEDID_END     | 2026-04-03 00:00:00.16 | SIP/aaaaaa-00000001 | 1000000000.01 | 1000000000.1 |
    '''
    )
    def test_recording_end_time_uses_latest_chan_end_when_no_mixmonitor_stop(self):
        self._assert_last_recordings_match(
            '1000000000.1',
            has_properties(
                start_time=dt.fromisoformat('2026-04-03 00:00:00.040000+00:00'),
                end_time=dt.fromisoformat('2026-04-03 00:00:00.120000+00:00'),
                path='/tmp/record.wav',
            ),
        )

    # An attended transfer: the transferring user's two recorded channels hang
    # up at the transfer, the caller and the new user talk on
    @raw_cels(
        '''\
eventtype                 | eventtime                  | userdeftype               | cid_name          | cid_num    | cid_ani   | cid_dnid  | exten     | context                                                   | channame                                                        | appname         | appdata                                                                                                                                                           | uniqueid       | linkedid       | peer                                                            | extra
--------------------------+----------------------------+---------------------------+-------------------+------------+-----------+-----------+-----------+-----------------------------------------------------------+-----------------------------------------------------------------+-----------------+-------------------------------------------------------------------------------------------------------------------------------------------------------------------+----------------+----------------+-----------------------------------------------------------------+-----------
CHAN_START                | 2026-11-18 10:45:32.434409 |                           |                   | 600000000  |           |           | 100200300 | ctx-TenantA-incall-518a1d9a-60de-4c2b-9393-4797d1fe3a9f   | PJSIP/trunk_24926f04-5e9a-40ac-8653-411e24f988ef_73307-00000043 |                 |                                                                                                                                                                   | 1794995132.180 | 1794995132.180 |                                                                 |
XIVO_INCALL               | 2026-11-18 10:45:32.676949 | XIVO_INCALL               |                   | 0600000000 | 600000000 | 100200300 | s         | did                                                       | PJSIP/trunk_24926f04-5e9a-40ac-8653-411e24f988ef_73307-00000043 | CELGenUserEvent | XIVO_INCALL,24926f04-5e9a-40ac-8653-411e24f988ef                                                                                                                  | 1794995132.180 | 1794995132.180 |                                                                 | {"extra":"24926f04-5e9a-40ac-8653-411e24f988ef"}
WAZO_CALL_LOG_DESTINATION | 2026-11-18 10:45:32.929025 | WAZO_CALL_LOG_DESTINATION |                   | 0600000000 | 600000000 | 100200300 | s         | user                                                      | PJSIP/trunk_24926f04-5e9a-40ac-8653-411e24f988ef_73307-00000043 | CELGenUserEvent | WAZO_CALL_LOG_DESTINATION,type: user,uuid: be067536-92ce-4466-965a-9956f3dc8b86,name: Sheldon Cooper                                                              | 1794995132.180 | 1794995132.180 |                                                                 | {"extra":"type: user,uuid: be067536-92ce-4466-965a-9956f3dc8b86,name: Sheldon Cooper"}
APP_START                 | 2026-11-18 10:45:33.007883 |                           |                   | 0600000000 | 600000000 | 100200300 | s         | user                                                      | PJSIP/trunk_24926f04-5e9a-40ac-8653-411e24f988ef_73307-00000043 | Dial            | PJSIP/PvQuq5eB/sip:6v94pdq6@127.0.0.1:60482;transport=WS;x-ast-orig-host=192.0.2.142:0&PJSIP/3lictoyT,10,htxU(wazo-record-answered^s^1)b(wazo-pre-dial-hooks^s^1) | 1794995132.180 | 1794995132.180 |                                                                 |
CHAN_START                | 2026-11-18 10:45:33.011254 |                           | Sheldon Cooper    | 8001       |           |           | s         | ctx-TenantA-internal-e106b768-66ae-43ca-a884-f8e8f5d78e86 | PJSIP/PvQuq5eB-00000044                                         |                 |                                                                                                                                                                   | 1794995133.181 | 1794995132.180 |                                                                 |
ANSWER                    | 2026-11-18 10:45:37.331432 |                           | Sheldon Cooper    | 8001       | 8001      |           | s         | ctx-TenantA-internal-e106b768-66ae-43ca-a884-f8e8f5d78e86 | PJSIP/PvQuq5eB-00000044                                         | AppDial         | (Outgoing Line)                                                                                                                                                   | 1794995133.181 | 1794995132.180 |                                                                 |
MIXMONITOR_START          | 2026-11-18 10:45:37.427504 |                           | Sheldon Cooper    | 8001       | 8001      |           | s         | wazo-record-answered                                      | PJSIP/PvQuq5eB-00000044                                         | AGI             | agi://127.0.0.1/record_answered                                                                                                                                   | 1794995133.181 | 1794995132.180 |                                                                 | {"filename":"/var/lib/wazo/sounds/tenants/24926f04-5e9a-40ac-8653-411e24f988ef/monitor/b06b7b62-0925-4bb2-b031-02672cc81187.wav","mixmonitor_id":"0x55f94431b760"}
ANSWER                    | 2026-11-18 10:45:37.492028 |                           |                   | 0600000000 | 600000000 | 100200300 | s         | user                                                      | PJSIP/trunk_24926f04-5e9a-40ac-8653-411e24f988ef_73307-00000043 | Dial            | PJSIP/PvQuq5eB/sip:6v94pdq6@127.0.0.1:60482;transport=WS;x-ast-orig-host=192.0.2.142:0&PJSIP/3lictoyT,10,htxU(wazo-record-answered^s^1)b(wazo-pre-dial-hooks^s^1) | 1794995132.180 | 1794995132.180 |                                                                 |
BRIDGE_ENTER              | 2026-11-18 10:45:37.493401 |                           | Sheldon Cooper    | 8001       | 8001      |           |           | ctx-TenantA-internal-e106b768-66ae-43ca-a884-f8e8f5d78e86 | PJSIP/PvQuq5eB-00000044                                         | AppDial         | (Outgoing Line)                                                                                                                                                   | 1794995133.181 | 1794995132.180 |                                                                 | {"bridge_id":"6d15e13c-5b2c-4011-8556-90f1be326a98","bridge_technology":"simple_bridge"}
BRIDGE_ENTER              | 2026-11-18 10:45:37.493735 |                           |                   | 0600000000 | 600000000 | 100200300 | s         | user                                                      | PJSIP/trunk_24926f04-5e9a-40ac-8653-411e24f988ef_73307-00000043 | Dial            | PJSIP/PvQuq5eB/sip:6v94pdq6@127.0.0.1:60482;transport=WS;x-ast-orig-host=192.0.2.142:0&PJSIP/3lictoyT,10,htxU(wazo-record-answered^s^1)b(wazo-pre-dial-hooks^s^1) | 1794995132.180 | 1794995132.180 | PJSIP/PvQuq5eB-00000044                                         | {"bridge_id":"6d15e13c-5b2c-4011-8556-90f1be326a98","bridge_technology":"simple_bridge"}
CHAN_START                | 2026-11-18 10:45:50.573669 |                           | Sheldon Cooper    | 8001       |           |           | 8006      | ctx-TenantA-internal-e106b768-66ae-43ca-a884-f8e8f5d78e86 | PJSIP/PvQuq5eB-00000045                                         |                 |                                                                                                                                                                   | 1794995150.184 | 1794995150.184 |                                                                 |
WAZO_CALL_LOG_DESTINATION | 2026-11-18 10:45:50.817443 | WAZO_CALL_LOG_DESTINATION | Sheldon Cooper    | 8001       | 8001      | 8006      | s         | user                                                      | PJSIP/PvQuq5eB-00000045                                         | CELGenUserEvent | WAZO_CALL_LOG_DESTINATION,type: user,uuid: af34aca6-c9a3-4a10-b539-6119026f7a89,name: Amy Farrah Fowler                                                           | 1794995150.184 | 1794995150.184 |                                                                 | {"extra":"type: user,uuid: af34aca6-c9a3-4a10-b539-6119026f7a89,name: Amy Farrah Fowler"}
APP_START                 | 2026-11-18 10:45:50.865540 |                           | Sheldon Cooper    | 8001       | 8001      | 8006      | s         | user                                                      | PJSIP/PvQuq5eB-00000045                                         | Dial            | PJSIP/017CCoy7/sip:sjuh67g1@127.0.0.1:60492;transport=WS;x-ast-orig-host=192.0.2.155:0,10,HTxXU(wazo-record-answered^s^1)b(wazo-pre-dial-hooks^s^1)               | 1794995150.184 | 1794995150.184 |                                                                 |
CHAN_START                | 2026-11-18 10:45:50.868954 |                           | Amy Farrah Fowler | 8006       |           |           | s         | ctx-TenantA-internal-e106b768-66ae-43ca-a884-f8e8f5d78e86 | PJSIP/017CCoy7-00000046                                         |                 |                                                                                                                                                                   | 1794995150.185 | 1794995150.184 |                                                                 |
ANSWER                    | 2026-11-18 10:45:54.674997 |                           | Amy Farrah Fowler | 8006       | 8006      |           | s         | ctx-TenantA-internal-e106b768-66ae-43ca-a884-f8e8f5d78e86 | PJSIP/017CCoy7-00000046                                         | AppDial         | (Outgoing Line)                                                                                                                                                   | 1794995150.185 | 1794995150.184 |                                                                 |
MIXMONITOR_START          | 2026-11-18 10:45:54.762125 |                           | Sheldon Cooper    | 8001       | 8001      | 8006      | s         | user                                                      | PJSIP/PvQuq5eB-00000045                                         | Dial            | PJSIP/017CCoy7/sip:sjuh67g1@127.0.0.1:60492;transport=WS;x-ast-orig-host=192.0.2.155:0,10,HTxXU(wazo-record-answered^s^1)b(wazo-pre-dial-hooks^s^1)               | 1794995150.184 | 1794995150.184 |                                                                 | {"filename":"/var/lib/wazo/sounds/tenants/24926f04-5e9a-40ac-8653-411e24f988ef/monitor/611f672d-8051-46df-b937-40342a1e4f22.wav","mixmonitor_id":"0x55f944eb5290"}
ANSWER                    | 2026-11-18 10:45:54.856971 |                           | Sheldon Cooper    | 8001       | 8001      | 8006      | s         | user                                                      | PJSIP/PvQuq5eB-00000045                                         | Dial            | PJSIP/017CCoy7/sip:sjuh67g1@127.0.0.1:60492;transport=WS;x-ast-orig-host=192.0.2.155:0,10,HTxXU(wazo-record-answered^s^1)b(wazo-pre-dial-hooks^s^1)               | 1794995150.184 | 1794995150.184 |                                                                 |
BRIDGE_ENTER              | 2026-11-18 10:45:54.858097 |                           | Amy Farrah Fowler | 8006       | 8006      |           |           | ctx-TenantA-internal-e106b768-66ae-43ca-a884-f8e8f5d78e86 | PJSIP/017CCoy7-00000046                                         | AppDial         | (Outgoing Line)                                                                                                                                                   | 1794995150.185 | 1794995150.184 |                                                                 | {"bridge_id":"742cb09b-67de-44b5-ae3e-0816ccb71938","bridge_technology":"simple_bridge"}
BRIDGE_ENTER              | 2026-11-18 10:45:54.858338 |                           | Sheldon Cooper    | 8001       | 8001      | 8006      | s         | user                                                      | PJSIP/PvQuq5eB-00000045                                         | Dial            | PJSIP/017CCoy7/sip:sjuh67g1@127.0.0.1:60492;transport=WS;x-ast-orig-host=192.0.2.155:0,10,HTxXU(wazo-record-answered^s^1)b(wazo-pre-dial-hooks^s^1)               | 1794995150.184 | 1794995150.184 | PJSIP/017CCoy7-00000046                                         | {"bridge_id":"742cb09b-67de-44b5-ae3e-0816ccb71938","bridge_technology":"simple_bridge"}
BRIDGE_EXIT               | 2026-11-18 10:46:07.402442 |                           | Amy Farrah Fowler | 8006       | 8006      |           |           | ctx-TenantA-internal-e106b768-66ae-43ca-a884-f8e8f5d78e86 | PJSIP/017CCoy7-00000046                                         | AppDial         | (Outgoing Line)                                                                                                                                                   | 1794995150.185 | 1794995150.184 | PJSIP/PvQuq5eB-00000045                                         | {"bridge_id":"742cb09b-67de-44b5-ae3e-0816ccb71938","bridge_technology":"simple_bridge"}
BRIDGE_EXIT               | 2026-11-18 10:46:07.402774 |                           | Sheldon Cooper    | 8001       | 8001      |           |           | ctx-TenantA-internal-e106b768-66ae-43ca-a884-f8e8f5d78e86 | PJSIP/PvQuq5eB-00000044                                         | AppDial         | (Outgoing Line)                                                                                                                                                   | 1794995133.181 | 1794995132.180 | PJSIP/trunk_24926f04-5e9a-40ac-8653-411e24f988ef_73307-00000043 | {"bridge_id":"6d15e13c-5b2c-4011-8556-90f1be326a98","bridge_technology":"simple_bridge"}
BRIDGE_ENTER              | 2026-11-18 10:46:07.402798 |                           | Amy Farrah Fowler | 8006       | 8006      |           |           | ctx-TenantA-internal-e106b768-66ae-43ca-a884-f8e8f5d78e86 | PJSIP/017CCoy7-00000046                                         | AppDial         | (Outgoing Line)                                                                                                                                                   | 1794995150.185 | 1794995132.180 | PJSIP/trunk_24926f04-5e9a-40ac-8653-411e24f988ef_73307-00000043 | {"bridge_id":"6d15e13c-5b2c-4011-8556-90f1be326a98","bridge_technology":"simple_bridge"}
ATTENDEDTRANSFER          | 2026-11-18 10:46:07.405029 |                           | Sheldon Cooper    | 8001       | 8001      | 8006      | s         | user                                                      | PJSIP/PvQuq5eB-00000045                                         | Dial            | PJSIP/017CCoy7/sip:sjuh67g1@127.0.0.1:60492;transport=WS;x-ast-orig-host=192.0.2.155:0,10,HTxXU(wazo-record-answered^s^1)b(wazo-pre-dial-hooks^s^1)               | 1794995150.184 | 1794995150.184 |                                                                 | {"bridge1_id":"742cb09b-67de-44b5-ae3e-0816ccb71938","channel2_name":"PJSIP/PvQuq5eB-00000044","channel2_uniqueid":"1794995133.181","bridge2_id":"6d15e13c-5b2c-4011-8556-90f1be326a98","transferee_channel_name":"PJSIP/017CCoy7-00000046","transferee_channel_uniqueid":"1794995150.185","transfer_target_channel_name":"PJSIP/trunk_24926f04-5e9a-40ac-8653-411e24f988ef_73307-00000043","transfer_target_channel_uniqueid":"1794995132.180"}
BRIDGE_EXIT               | 2026-11-18 10:46:07.405777 |                           | Sheldon Cooper    | 8001       | 8001      | 8006      | s         | user                                                      | PJSIP/PvQuq5eB-00000045                                         | Dial            | PJSIP/017CCoy7/sip:sjuh67g1@127.0.0.1:60492;transport=WS;x-ast-orig-host=192.0.2.155:0,10,HTxXU(wazo-record-answered^s^1)b(wazo-pre-dial-hooks^s^1)               | 1794995150.184 | 1794995150.184 |                                                                 | {"bridge_id":"742cb09b-67de-44b5-ae3e-0816ccb71938","bridge_technology":"simple_bridge"}
HANGUP                    | 2026-11-18 10:46:07.408480 |                           | Sheldon Cooper    | 8001       | 8001      | 8006      | s         | user                                                      | PJSIP/PvQuq5eB-00000045                                         |                 |                                                                                                                                                                   | 1794995150.184 | 1794995150.184 |                                                                 | {"hangupcause":16,"hangupsource":"","dialstatus":"ANSWER"}
CHAN_END                  | 2026-11-18 10:46:07.408480 |                           | Sheldon Cooper    | 8001       | 8001      | 8006      | s         | user                                                      | PJSIP/PvQuq5eB-00000045                                         |                 |                                                                                                                                                                   | 1794995150.184 | 1794995150.184 |                                                                 |
LINKEDID_END              | 2026-11-18 10:46:07.408480 |                           | Sheldon Cooper    | 8001       | 8001      | 8006      | s         | user                                                      | PJSIP/PvQuq5eB-00000045                                         |                 |                                                                                                                                                                   | 1794995150.184 | 1794995150.184 |                                                                 |
HANGUP                    | 2026-11-18 10:46:07.410999 |                           | Sheldon Cooper    | 8001       | 8001      |           |           | ctx-TenantA-internal-e106b768-66ae-43ca-a884-f8e8f5d78e86 | PJSIP/PvQuq5eB-00000044                                         | AppDial         | (Outgoing Line)                                                                                                                                                   | 1794995133.181 | 1794995132.180 |                                                                 | {"hangupcause":16,"hangupsource":"","dialstatus":""}
CHAN_END                  | 2026-11-18 10:46:07.410999 |                           | Sheldon Cooper    | 8001       | 8001      |           |           | ctx-TenantA-internal-e106b768-66ae-43ca-a884-f8e8f5d78e86 | PJSIP/PvQuq5eB-00000044                                         | AppDial         | (Outgoing Line)                                                                                                                                                   | 1794995133.181 | 1794995132.180 |                                                                 |
BRIDGE_EXIT               | 2026-11-18 10:46:18.855109 |                           | Amy Farrah Fowler | 8006       | 8006      |           |           | ctx-TenantA-internal-e106b768-66ae-43ca-a884-f8e8f5d78e86 | PJSIP/017CCoy7-00000046                                         | AppDial         | (Outgoing Line)                                                                                                                                                   | 1794995150.185 | 1794995132.180 | PJSIP/trunk_24926f04-5e9a-40ac-8653-411e24f988ef_73307-00000043 | {"bridge_id":"6d15e13c-5b2c-4011-8556-90f1be326a98","bridge_technology":"simple_bridge"}
BRIDGE_EXIT               | 2026-11-18 10:46:18.855903 |                           |                   | 0600000000 | 600000000 | 100200300 | s         | user                                                      | PJSIP/trunk_24926f04-5e9a-40ac-8653-411e24f988ef_73307-00000043 | Dial            | PJSIP/PvQuq5eB/sip:6v94pdq6@127.0.0.1:60482;transport=WS;x-ast-orig-host=192.0.2.142:0&PJSIP/3lictoyT,10,htxU(wazo-record-answered^s^1)b(wazo-pre-dial-hooks^s^1) | 1794995132.180 | 1794995132.180 |                                                                 | {"bridge_id":"6d15e13c-5b2c-4011-8556-90f1be326a98","bridge_technology":"simple_bridge"}
HANGUP                    | 2026-11-18 10:46:18.856807 |                           | Amy Farrah Fowler | 8006       | 8006      |           |           | ctx-TenantA-internal-e106b768-66ae-43ca-a884-f8e8f5d78e86 | PJSIP/017CCoy7-00000046                                         | AppDial         | (Outgoing Line)                                                                                                                                                   | 1794995150.185 | 1794995132.180 |                                                                 | {"hangupcause":16,"hangupsource":"PJSIP/017CCoy7-00000046","dialstatus":""}
CHAN_END                  | 2026-11-18 10:46:18.856807 |                           | Amy Farrah Fowler | 8006       | 8006      |           |           | ctx-TenantA-internal-e106b768-66ae-43ca-a884-f8e8f5d78e86 | PJSIP/017CCoy7-00000046                                         | AppDial         | (Outgoing Line)                                                                                                                                                   | 1794995150.185 | 1794995132.180 |                                                                 |
HANGUP                    | 2026-11-18 10:46:18.857708 |                           |                   | 0600000000 | 600000000 | 100200300 | s         | user                                                      | PJSIP/trunk_24926f04-5e9a-40ac-8653-411e24f988ef_73307-00000043 |                 |                                                                                                                                                                   | 1794995132.180 | 1794995132.180 |                                                                 | {"hangupcause":16,"hangupsource":"PJSIP/017CCoy7-00000046","dialstatus":"ANSWER"}
CHAN_END                  | 2026-11-18 10:46:18.857708 |                           |                   | 0600000000 | 600000000 | 100200300 | s         | user                                                      | PJSIP/trunk_24926f04-5e9a-40ac-8653-411e24f988ef_73307-00000043 |                 |                                                                                                                                                                   | 1794995132.180 | 1794995132.180 |                                                                 |
LINKEDID_END              | 2026-11-18 10:46:18.857708 |                           |                   | 0600000000 | 600000000 | 100200300 | s         | user                                                      | PJSIP/trunk_24926f04-5e9a-40ac-8653-411e24f988ef_73307-00000043 |                 |                                                                                                                                                                   | 1794995132.180 | 1794995132.180 |                                                                 |
''',
        row_count=36,
    )
    def test_recordings_end_when_their_channel_hangs_up_after_attended_transfer(self):
        self._assert_last_recordings_match(
            '1794995132.180',
            has_properties(
                start_time=dt.fromisoformat('2026-11-18 10:45:37.427504+00:00'),
                end_time=dt.fromisoformat('2026-11-18 10:46:07.410999+00:00'),
            ),
            has_properties(
                start_time=dt.fromisoformat('2026-11-18 10:45:54.762125+00:00'),
                end_time=dt.fromisoformat('2026-11-18 10:46:07.408480+00:00'),
            ),
        )
