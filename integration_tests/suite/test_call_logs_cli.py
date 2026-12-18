# Copyright 2020-2026 The Wazo Authors  (see the AUTHORS file)
# SPDX-License-Identifier: GPL-3.0-or-later

from datetime import datetime as dt
from datetime import timedelta as td
from datetime import timezone
from uuid import UUID

from hamcrest import (
    assert_that,
    contains_exactly,
    contains_inanyorder,
    contains_string,
    empty,
    equal_to,
    has_properties,
    is_not,
    not_none,
)
from xivo_dao.alchemy.cel import CEL

from wazo_call_logd.database.models import CallLog, Recording

from .helpers.base import RawCelIntegrationTest, cdr, raw_cels
from .helpers.constants import NOW, OTHER_TENANT
from .helpers.database import call_log, cel, recording
from .helpers.wait_strategy import CallLogdEverythingUpWaitStrategy


def _complete_call_cels(day: str, call_id: int) -> str:
    rows = [
        ('CHAN_START', '00', '1002', '1001', 'default', 'SIP/z77kvm-00000028', 1),
        ('APP_START', '01', '1002', 's', 'user', 'SIP/z77kvm-00000028', 1),
        ('CHAN_START', '02', '1001', 's', 'default', 'SIP/hg63xv-00000013', 2),
        ('ANSWER', '03', '1001', 's', 'default', 'SIP/hg63xv-00000013', 2),
        ('ANSWER', '04', '1002', 's', 'user', 'SIP/z77kvm-00000028', 1),
        ('BRIDGE_START', '05', '1002', 's', 'user', 'SIP/z77kvm-00000028', 1),
        ('BRIDGE_END', '06', '1002', 's', 'user', 'SIP/z77kvm-00000028', 1),
        ('HANGUP', '07', '1001', '', 'user', 'SIP/hg63xv-00000013', 2),
        ('CHAN_END', '08', '1001', '', 'user', 'SIP/hg63xv-00000013', 2),
        ('HANGUP', '09', '1002', 's', 'user', 'SIP/z77kvm-00000028', 1),
        ('CHAN_END', '10', '1002', 's', 'user', 'SIP/z77kvm-00000028', 1),
        ('LINKEDID_END', '11', '1002', 's', 'user', 'SIP/z77kvm-00000028', 1),
    ]
    linkedid = f'137599478{call_id}.1'
    return '\n'.join(
        f'{eventtype} | {day} 09:00:{second} | {cid_num} | {exten} | {context} '
        f'| {channame} | 137599478{call_id}.{leg} | {linkedid}'
        for eventtype, second, cid_num, exten, context, channame, leg in rows
    )


CALLS_ON_THREE_DAYS = '\n'.join(
    [
        'eventtype | eventtime | cid_num | exten | context | channame '
        '| uniqueid | linkedid',
        _complete_call_cels('2013-01-01', 1),
        _complete_call_cels('2013-01-02', 2),
        _complete_call_cels('2013-01-03', 3),
    ]
)

RECORDED_CALL_RECORDING_UUID = UUID('aaf26cdf-7e59-4630-b703-9c0bfb7c158c')
RECORDED_CALL_CELS = '''\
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


class TestCallLogGeneration(RawCelIntegrationTest):
    asset = 'base'
    wait_strategy = CallLogdEverythingUpWaitStrategy()

    @raw_cels(
        '''\
eventtype    | eventtime                  | cid_name | cid_num | exten | context | channame            |      uniqueid |      linkedid

CHAN_START   | 2015-06-18 14:17:15.314919 | Elès 45  | 1045    | 1001  | default | SIP/as2mkq-0000002f | 1434651435.47 | 1434651435.47
APP_START    | 2015-06-18 14:17:15.418728 | Elès 45  | 1045    | s     | user    | SIP/as2mkq-0000002f | 1434651435.47 | 1434651435.47
CHAN_START   | 2015-06-18 14:17:15.42325  | Elès 01  | 1001    | s     | default | SIP/je5qtq-00000030 | 1434651435.48 | 1434651435.47
ANSWER       | 2015-06-18 14:17:17.632403 | Elès 01  | 1001    | s     | default | SIP/je5qtq-00000030 | 1434651435.48 | 1434651435.47
ANSWER       | 2015-06-18 14:17:17.641401 | Elès 45  | 1045    | s     | user    | SIP/as2mkq-0000002f | 1434651435.47 | 1434651435.47
BRIDGE_ENTER | 2015-06-18 14:17:17.642693 | Elès 45  | 1045    | s     | user    | SIP/as2mkq-0000002f | 1434651435.47 | 1434651435.47
BRIDGE_ENTER | 2015-06-18 14:17:17.644112 | Elès 01  | 1001    |       | default | SIP/je5qtq-00000030 | 1434651435.48 | 1434651435.47
BRIDGE_EXIT  | 2015-06-18 14:17:22.249479 | Elès 01  | 1001    |       | default | SIP/je5qtq-00000030 | 1434651435.48 | 1434651435.47
HANGUP       | 2015-06-18 14:17:22.259363 | Elès 01  | 1001    |       | default | SIP/je5qtq-00000030 | 1434651435.48 | 1434651435.47
CHAN_END     | 2015-06-18 14:17:22.260562 | Elès 01  | 1001    |       | default | SIP/je5qtq-00000030 | 1434651435.48 | 1434651435.47
BRIDGE_EXIT  | 2015-06-18 14:17:22.261986 | Elès 45  | 1045    | s     | user    | SIP/as2mkq-0000002f | 1434651435.47 | 1434651435.47
HANGUP       | 2015-06-18 14:17:22.263564 | Elès 45  | 1045    | s     | user    | SIP/as2mkq-0000002f | 1434651435.47 | 1434651435.47
CHAN_END     | 2015-06-18 14:17:22.264727 | Elès 45  | 1045    | s     | user    | SIP/as2mkq-0000002f | 1434651435.47 | 1434651435.47
LINKEDID_END | 2015-06-18 14:17:22.266043 | Elès 45  | 1045    | s     | user    | SIP/as2mkq-0000002f | 1434651435.47 | 1434651435.47
CHAN_START   | 2015-06-18 14:17:24.135378 | Elès 45  | 1045    | 1001  | default | SIP/as2mkq-00000031 | 1434651444.49 | 1434651444.49
APP_START    | 2015-06-18 14:17:24.938839 | Elès 45  | 1045    | s     | user    | SIP/as2mkq-00000031 | 1434651444.49 | 1434651444.49
CHAN_START   | 2015-06-18 14:17:24.943746 | Elès 01  | 1001    | s     | default | SIP/je5qtq-00000032 | 1434651444.50 | 1434651444.49
ANSWER       | 2015-06-18 14:17:27.124748 | Elès 01  | 1001    | s     | default | SIP/je5qtq-00000032 | 1434651444.50 | 1434651444.49
ANSWER       | 2015-06-18 14:17:27.134133 | Elès 45  | 1045    | s     | user    | SIP/as2mkq-00000031 | 1434651444.49 | 1434651444.49
BRIDGE_ENTER | 2015-06-18 14:17:27.135653 | Elès 45  | 1045    | s     | user    | SIP/as2mkq-00000031 | 1434651444.49 | 1434651444.49
BRIDGE_ENTER | 2015-06-18 14:17:27.136997 | Elès 01  | 1001    |       | default | SIP/je5qtq-00000032 | 1434651444.50 | 1434651444.49
BRIDGE_EXIT  | 2015-06-18 14:17:30.54609  | Elès 45  | 1045    | s     | user    | SIP/as2mkq-00000031 | 1434651444.49 | 1434651444.49
HANGUP       | 2015-06-18 14:17:30.556918 | Elès 45  | 1045    | s     | user    | SIP/as2mkq-00000031 | 1434651444.49 | 1434651444.49
CHAN_END     | 2015-06-18 14:17:30.558334 | Elès 45  | 1045    | s     | user    | SIP/as2mkq-00000031 | 1434651444.49 | 1434651444.49
BRIDGE_EXIT  | 2015-06-18 14:17:30.559702 | Elès 01  | 1001    |       | default | SIP/je5qtq-00000032 | 1434651444.50 | 1434651444.49
HANGUP       | 2015-06-18 14:17:30.561057 | Elès 01  | 1001    |       | default | SIP/je5qtq-00000032 | 1434651444.50 | 1434651444.49
CHAN_END     | 2015-06-18 14:17:30.562551 | Elès 01  | 1001    |       | default | SIP/je5qtq-00000032 | 1434651444.50 | 1434651444.49
LINKEDID_END | 2015-06-18 14:17:30.563808 | Elès 01  | 1001    |       | default | SIP/je5qtq-00000032 | 1434651444.50 | 1434651444.49
CHAN_START   | 2015-06-18 14:17:32.195429 | Elès 45  | 1045    | 1001  | default | SIP/as2mkq-00000033 | 1434651452.51 | 1434651452.51
APP_START    | 2015-06-18 14:17:32.296484 | Elès 45  | 1045    | s     | user    | SIP/as2mkq-00000033 | 1434651452.51 | 1434651452.51
CHAN_START   | 2015-06-18 14:17:32.301413 | Elès 01  | 1001    | s     | default | SIP/je5qtq-00000034 | 1434651452.52 | 1434651452.51
ANSWER       | 2015-06-18 14:17:34.066573 | Elès 01  | 1001    | s     | default | SIP/je5qtq-00000034 | 1434651452.52 | 1434651452.51
ANSWER       | 2015-06-18 14:17:34.079356 | Elès 45  | 1045    | s     | user    | SIP/as2mkq-00000033 | 1434651452.51 | 1434651452.51
BRIDGE_ENTER | 2015-06-18 14:17:34.080717 | Elès 45  | 1045    | s     | user    | SIP/as2mkq-00000033 | 1434651452.51 | 1434651452.51
BRIDGE_ENTER | 2015-06-18 14:17:34.082069 | Elès 01  | 1001    |       | default | SIP/je5qtq-00000034 | 1434651452.52 | 1434651452.51
BRIDGE_EXIT  | 2015-06-18 14:17:37.528919 | Elès 01  | 1001    |       | default | SIP/je5qtq-00000034 | 1434651452.52 | 1434651452.51
HANGUP       | 2015-06-18 14:17:37.538345 | Elès 01  | 1001    |       | default | SIP/je5qtq-00000034 | 1434651452.52 | 1434651452.51
CHAN_END     | 2015-06-18 14:17:37.539689 | Elès 01  | 1001    |       | default | SIP/je5qtq-00000034 | 1434651452.52 | 1434651452.51
BRIDGE_EXIT  | 2015-06-18 14:17:37.54106  | Elès 45  | 1045    | s     | user    | SIP/as2mkq-00000033 | 1434651452.51 | 1434651452.51
HANGUP       | 2015-06-18 14:17:37.542328 | Elès 45  | 1045    | s     | user    | SIP/as2mkq-00000033 | 1434651452.51 | 1434651452.51
CHAN_END     | 2015-06-18 14:17:37.544217 | Elès 45  | 1045    | s     | user    | SIP/as2mkq-00000033 | 1434651452.51 | 1434651452.51
LINKEDID_END | 2015-06-18 14:17:37.545342 | Elès 45  | 1045    | s     | user    | SIP/as2mkq-00000033 | 1434651452.51 | 1434651452.51
        '''
    )
    def test_does_not_process_more_cel_than_cel_count_param(self):
        with self.no_call_logs():
            self.docker_exec(['wazo-call-logs', '-D', '--cel-count', '12'])

            with self.database.queries() as queries:
                call_logs = queries.find_all_call_log()
                assert_that(
                    call_logs,
                    contains_inanyorder(
                        has_properties(
                            date=dt.fromisoformat('2015-06-18 14:17:32.195429+00:00'),
                            date_answer=dt.fromisoformat(
                                '2015-06-18 14:17:34.080717+00:00'
                            ),
                            date_end=dt.fromisoformat(
                                '2015-06-18 14:17:37.544217+00:00'
                            ),
                        )
                    ),
                )

    @raw_cels(
        '''\
eventtype    | eventtime           | cid_name      | cid_num | exten | context | channame            |     uniqueid |     linkedid

CHAN_START   | 2013-01-01 08:00:00 | Bob Marley    |    1002 | 1001  | default | SIP/z77kvm-00000028 | 1375994780.1 | 1375994780.1
APP_START    | 2013-01-01 08:00:01 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994780.1 | 1375994780.1
CHAN_START   | 2013-01-01 08:00:02 | Alice Aglisse |    1001 | s     | default | SIP/hg63xv-00000013 | 1375994780.2 | 1375994780.1
ANSWER       | 2013-01-01 08:00:03 | Alice Aglisse |    1001 | s     | default | SIP/hg63xv-00000013 | 1375994780.2 | 1375994780.1
ANSWER       | 2013-01-01 08:00:04 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994780.1 | 1375994780.1
BRIDGE_START | 2013-01-01 08:00:05 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994780.1 | 1375994780.1
BRIDGE_END   | 2013-01-01 08:00:06 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994780.1 | 1375994780.1
HANGUP       | 2013-01-01 08:00:07 | Alice Aglisse |    1001 |       | user    | SIP/hg63xv-00000013 | 1375994780.2 | 1375994780.1
CHAN_END     | 2013-01-01 08:00:08 | Alice Aglisse |    1001 |       | user    | SIP/hg63xv-00000013 | 1375994780.2 | 1375994780.1
HANGUP       | 2013-01-01 08:00:09 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994780.1 | 1375994780.1
CHAN_END     | 2013-01-01 08:00:10 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994780.1 | 1375994780.1
LINKEDID_END | 2013-01-01 08:00:11 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994780.1 | 1375994780.1
CHAN_START   | 2013-01-01 09:00:00 | Bob Marley    |    1002 | 1001  | default | SIP/z77kvm-00000028 | 1375994781.1 | 1375994781.1
APP_START    | 2013-01-01 09:00:01 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994781.1 | 1375994781.1
CHAN_START   | 2013-01-01 09:00:02 | Alice Aglisse |    1001 | s     | default | SIP/hg63xv-00000013 | 1375994781.2 | 1375994781.1
ANSWER       | 2013-01-01 09:00:03 | Alice Aglisse |    1001 | s     | default | SIP/hg63xv-00000013 | 1375994781.2 | 1375994781.1
ANSWER       | 2013-01-01 09:00:04 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994781.1 | 1375994781.1
BRIDGE_START | 2013-01-01 09:00:05 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994781.1 | 1375994781.1
BRIDGE_END   | 2013-01-01 09:00:06 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994781.1 | 1375994781.1
HANGUP       | 2013-01-01 09:00:07 | Alice Aglisse |    1001 |       | user    | SIP/hg63xv-00000013 | 1375994781.2 | 1375994781.1
CHAN_END     | 2013-01-01 09:00:08 | Alice Aglisse |    1001 |       | user    | SIP/hg63xv-00000013 | 1375994781.2 | 1375994781.1
HANGUP       | 2013-01-01 09:00:09 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994781.1 | 1375994781.1
CHAN_END     | 2013-01-01 09:00:10 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994781.1 | 1375994781.1
LINKEDID_END | 2013-01-01 09:00:11 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994781.1 | 1375994781.1
CHAN_START   | 2013-01-01 10:00:00 | Bob Marley    |    1002 | 1001  | default | SIP/z77kvm-00000028 | 1375994782.1 | 1375994782.1
APP_START    | 2013-01-01 10:00:01 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994782.1 | 1375994782.1
CHAN_START   | 2013-01-01 10:00:02 | Alice Aglisse |    1001 | s     | default | SIP/hg63xv-00000013 | 1375994782.2 | 1375994782.1
ANSWER       | 2013-01-01 10:00:03 | Alice Aglisse |    1001 | s     | default | SIP/hg63xv-00000013 | 1375994782.2 | 1375994782.1
ANSWER       | 2013-01-01 10:00:04 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994782.1 | 1375994782.1
BRIDGE_START | 2013-01-01 10:00:05 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994782.1 | 1375994782.1
BRIDGE_END   | 2013-01-01 10:00:06 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994782.1 | 1375994782.1
HANGUP       | 2013-01-01 10:00:07 | Alice Aglisse |    1001 |       | user    | SIP/hg63xv-00000013 | 1375994782.2 | 1375994782.1
CHAN_END     | 2013-01-01 10:00:08 | Alice Aglisse |    1001 |       | user    | SIP/hg63xv-00000013 | 1375994782.2 | 1375994782.1
HANGUP       | 2013-01-01 10:00:09 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994782.1 | 1375994782.1
CHAN_END     | 2013-01-01 10:00:10 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994782.1 | 1375994782.1
LINKEDID_END | 2013-01-01 10:00:11 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994782.1 | 1375994782.1
        '''
    )
    def test_process_cel_after_those_already_processed(self):
        with self.no_call_logs():
            self.docker_exec(['wazo-call-logs', '-D', '--cel-count', '12'])
            self.docker_exec(['wazo-call-logs', '-D', '--cel-count', '12'])

            with self.database.queries() as queries:
                call_logs = queries.find_all_call_log()
                assert_that(
                    call_logs,
                    contains_inanyorder(
                        has_properties(
                            date=dt.fromisoformat('2013-01-01 09:00:00+00:00'),
                            date_answer=dt.fromisoformat('2013-01-01 09:00:05+00:00'),
                            date_end=dt.fromisoformat('2013-01-01 09:00:10+00:00'),
                        ),
                        has_properties(
                            date=dt.fromisoformat('2013-01-01 10:00:00+00:00'),
                            date_answer=dt.fromisoformat('2013-01-01 10:00:05+00:00'),
                            date_end=dt.fromisoformat('2013-01-01 10:00:10+00:00'),
                        ),
                    ),
                )

    @raw_cels(
        '''\
eventtype    | eventtime           | cid_name      | cid_num | exten | context | channame            |     uniqueid |     linkedid

CHAN_START   | 2013-01-01 08:00:00 | Bob Marley    |    1002 | 1001  | default | SIP/z77kvm-00000028 | 1375994780.1 | 1375994780.1
APP_START    | 2013-01-01 08:00:01 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994780.1 | 1375994780.1
CHAN_START   | 2013-01-01 08:00:02 | Alice Aglisse |    1001 | s     | default | SIP/hg63xv-00000013 | 1375994780.2 | 1375994780.1
ANSWER       | 2013-01-01 08:00:03 | Alice Aglisse |    1001 | s     | default | SIP/hg63xv-00000013 | 1375994780.2 | 1375994780.1
ANSWER       | 2013-01-01 08:00:04 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994780.1 | 1375994780.1
BRIDGE_START | 2013-01-01 08:00:05 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994780.1 | 1375994780.1
BRIDGE_END   | 2013-01-01 08:00:06 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994780.1 | 1375994780.1
HANGUP       | 2013-01-01 08:00:07 | Alice Aglisse |    1001 |       | user    | SIP/hg63xv-00000013 | 1375994780.2 | 1375994780.1
CHAN_END     | 2013-01-01 08:00:08 | Alice Aglisse |    1001 |       | user    | SIP/hg63xv-00000013 | 1375994780.2 | 1375994780.1
HANGUP       | 2013-01-01 08:00:09 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994780.1 | 1375994780.1
CHAN_END     | 2013-01-01 08:00:10 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994780.1 | 1375994780.1
LINKEDID_END | 2013-01-01 08:00:11 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994780.1 | 1375994780.1
        '''
    )
    def test_process_complete_call(self):
        with self.no_call_logs():
            self.docker_exec(['wazo-call-logs', '-D', '--cel-count', '1'])

            with self.database.queries() as queries:
                call_logs = queries.find_all_call_log()
                assert_that(
                    call_logs,
                    contains_inanyorder(
                        has_properties(
                            date=dt.fromisoformat('2013-01-01 08:00:00+00:00'),
                            date_answer=dt.fromisoformat('2013-01-01 08:00:05+00:00'),
                            date_end=dt.fromisoformat('2013-01-01 08:00:10+00:00'),
                        ),
                    ),
                )

    @call_log(
        **{'id': 42},
        date='2013-01-01 08:00:00',
        date_answer='2013-01-01 08:00:05',
        date_end=None,
        source_name='Bob Marley.',
        source_exten='1002',
        destination_exten='6666',
    )
    @raw_cels(
        '''\
eventtype    | eventtime           | cid_name      | cid_num | exten | context | channame            |     uniqueid |     linkedid | call_log_id

CHAN_START   | 2013-01-01 08:00:00 | Bob Marley    |    1002 | 1001  | default | SIP/z77kvm-00000028 | 1375994780.1 | 1375994780.1 |          42
APP_START    | 2013-01-01 08:00:01 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994780.1 | 1375994780.1 |          42
CHAN_START   | 2013-01-01 08:00:02 | Alice Aglisse |    1001 | s     | default | SIP/hg63xv-00000013 | 1375994780.2 | 1375994780.1 |          42
ANSWER       | 2013-01-01 08:00:03 | Alice Aglisse |    1001 | s     | default | SIP/hg63xv-00000013 | 1375994780.2 | 1375994780.1 |          42
ANSWER       | 2013-01-01 08:00:04 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994780.1 | 1375994780.1 |          42
BRIDGE_START | 2013-01-01 08:00:05 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994780.1 | 1375994780.1 |          42
BRIDGE_END   | 2013-01-01 08:00:06 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994780.1 | 1375994780.1 |
HANGUP       | 2013-01-01 08:00:07 | Alice Aglisse |    1001 |       | user    | SIP/hg63xv-00000013 | 1375994780.2 | 1375994780.1 |
CHAN_END     | 2013-01-01 08:00:08 | Alice Aglisse |    1001 |       | user    | SIP/hg63xv-00000013 | 1375994780.2 | 1375994780.1 |
HANGUP       | 2013-01-01 08:00:09 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994780.1 | 1375994780.1 |
CHAN_END     | 2013-01-01 08:00:10 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994780.1 | 1375994780.1 |
LINKEDID_END | 2013-01-01 08:00:11 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994780.1 | 1375994780.1 |
        '''
    )
    def test_process_partially_processed_call(self):
        with self.no_call_logs():
            self.docker_exec(['wazo-call-logs', '-D', '--cel-count', '20'])

            with self.database.queries() as queries:
                call_logs = queries.find_all_call_log()
                assert_that(
                    call_logs,
                    contains_inanyorder(
                        has_properties(
                            date=dt.fromisoformat('2013-01-01 08:00:00+00:00'),
                            date_answer=dt.fromisoformat('2013-01-01 08:00:05+00:00'),
                            date_end=dt.fromisoformat('2013-01-01 08:00:10+00:00'),
                            source_name='Bob Marley',
                            source_exten='1002',
                            destination_exten='1001',
                            source_line_identity='sip/z77kvm',
                            destination_line_identity='sip/hg63xv',
                        ),
                    ),
                )

    @raw_cels(CALLS_ON_THREE_DAYS)
    def test_generate_from_date_range_includes_end_date(self):
        with self.no_call_logs():
            self.docker_exec(
                [
                    'wazo-call-logs',
                    '-D',
                    '--start-date',
                    '2013-01-02',
                    '--end-date',
                    '2013-01-02',
                ]
            )

            with self.database.queries() as queries:
                call_logs = queries.find_all_call_log()
                dates = [call_log.date for call_log in call_logs]
                assert dates == [dt.fromisoformat('2013-01-02 09:00:00+00:00')]

    @raw_cels(CALLS_ON_THREE_DAYS)
    def test_generate_from_start_date_without_end_date(self):
        with self.no_call_logs():
            self.docker_exec(['wazo-call-logs', '-D', '--start-date', '2013-01-02'])

            with self.database.queries() as queries:
                call_logs = queries.find_all_call_log()
                dates = {call_log.date for call_log in call_logs}
                assert dates == {
                    dt.fromisoformat('2013-01-02 09:00:00+00:00'),
                    dt.fromisoformat('2013-01-03 09:00:00+00:00'),
                }

    def test_generate_rejects_invalid_date_options(self):
        invalid_options = [
            ['--start-date', '2013-01-02', '--days', '1'],
            ['--start-date', '2013-01-02', '--cel-count', '12'],
            ['--end-date', '2013-01-02'],
            ['--start-date', '2013-01-02', '--end-date', '2013-01-01'],
            ['--start-date', 'not-a-date'],
            ['delete', '--start-date', '2013-01-02'],
        ]
        for options in invalid_options:
            returncode = self.docker_exec(
                ['wazo-call-logs', '-D', *options], return_attr='returncode'
            )
            assert returncode == 2, options

    def test_only_one_cli_can_be_executed(self):
        output = self.docker_exec(['sh', '-c', 'wazo-call-logs -D & wazo-call-logs -D'])
        assert_that(
            output.decode('utf-8'),
            contains_string('An other instance of ourself is probably running'),
        )

    @recording(
        uuid=RECORDED_CALL_RECORDING_UUID,
        call_log_id=None,
        tenant_uuid=OTHER_TENANT,
        path='/var/lib/wazo/sounds/tenants/moved/monitor/recording.wav',
        start_time=dt(2021, 1, 1, 0, 0, 1, tzinfo=timezone.utc),
        end_time=dt(2021, 1, 1, 0, 0, 2, tzinfo=timezone.utc),
    )
    @raw_cels(RECORDED_CALL_CELS)
    def test_generate_again_links_back_unlinked_recording(self, *_):
        self.addCleanup(self.docker_exec, ['wazo-call-logs', '-D', 'delete', '--all'])
        self.docker_exec(['wazo-call-logs', '-D', 'delete', '--all'])

        returncode = self.docker_exec(
            ['wazo-call-logs', '-D', '--cel-count', '20'], return_attr='returncode'
        )

        assert_that(returncode, equal_to(0))
        call_log = self.session.query(CallLog).one()
        recording = self.session.get(Recording, RECORDED_CALL_RECORDING_UUID)
        assert_that(recording.call_log_id, not_none())
        assert_that(str(call_log.tenant_uuid), is_not(equal_to(str(OTHER_TENANT))))
        assert_that(
            recording,
            has_properties(
                call_log_id=call_log.id,
                tenant_uuid=OTHER_TENANT,
                path='/var/lib/wazo/sounds/tenants/moved/monitor/recording.wav',
                start_time=dt(2021, 1, 1, 0, 0, 1, tzinfo=timezone.utc),
                end_time=dt(2021, 1, 1, 0, 0, 2, tzinfo=timezone.utc),
            ),
        )

    @cel(call_log_id=1)
    @call_log(**cdr(id_=1))
    @recording(call_log_id=1)
    def test_delete_all(self, cel, _):
        self.docker_exec(['wazo-call-logs', '-D', 'delete', '--all'])
        result = self.session.query(Recording).all()
        assert_that(result, empty())

        result = self.session.query(CallLog).all()
        assert_that(result, empty())

        result = self.cel_session.query(CEL).filter(CEL.id == cel['id']).first()
        assert_that(result, has_properties(call_log_id=None))

    @call_log(**cdr(id_=1, start_time=NOW))
    @recording(call_log_id=1)
    @call_log(**cdr(id_=2, start_time=NOW - td(days=2)))
    @recording(call_log_id=2)
    @raw_cels(
        '''\
        eventtype    | eventtime           | cid_name      | cid_num | exten | context | channame            |     uniqueid |     linkedid | call_log_id
        CHAN_START   | 2013-01-01 08:00:00 | Bob Marley    |    1002 | 1001  | default | SIP/z77kvm-00000028 | 1375994780.1 | 1375994780.1 | 1
        APP_START    | 2013-01-01 08:00:01 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994780.1 | 1375994780.1 | 1
        CHAN_START   | 2013-01-01 08:00:02 | Alice Aglisse |    1001 | s     | default | SIP/hg63xv-00000013 | 1375994780.2 | 1375994780.1 | 1
        ANSWER       | 2013-01-01 08:00:03 | Alice Aglisse |    1001 | s     | default | SIP/hg63xv-00000013 | 1375994780.2 | 1375994780.1 | 1
        ANSWER       | 2013-01-01 08:00:04 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994780.1 | 1375994780.1 | 1
        BRIDGE_START | 2013-01-01 08:00:05 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994780.1 | 1375994780.1 | 1
        BRIDGE_END   | 2013-01-01 08:00:06 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994780.1 | 1375994780.1 | 1
        HANGUP       | 2013-01-01 08:00:07 | Alice Aglisse |    1001 |       | user    | SIP/hg63xv-00000013 | 1375994780.2 | 1375994780.1 | 1
        CHAN_END     | 2013-01-01 08:00:08 | Alice Aglisse |    1001 |       | user    | SIP/hg63xv-00000013 | 1375994780.2 | 1375994780.1 | 1
        HANGUP       | 2013-01-01 08:00:09 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994780.1 | 1375994780.1 | 1
        CHAN_END     | 2013-01-01 08:00:10 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994780.1 | 1375994780.1 | 1
        LINKEDID_END | 2013-01-01 08:00:11 | Bob Marley    |    1002 | s     | user    | SIP/z77kvm-00000028 | 1375994780.1 | 1375994780.1 | 1
        '''
    )
    def test_delete_older(self, *_):
        with self.cel_database.queries() as queries:
            result = queries.find_all_cels()
            assert len(result) == 12
            assert all(cel.call_log_id == 1 for cel in result)

        self.docker_exec(['wazo-call-logs', '-D', 'delete', '--days', '1'])

        with self.database.queries() as queries:
            result = queries.find_all_call_log()
            assert_that(result, contains_exactly(has_properties(id=2)))

            result = queries.find_all_recordings()
            assert_that(result, contains_exactly(has_properties(call_log_id=2)))

        unprocessed_cels = (
            self.cel_session.query(CEL).filter(CEL.call_log_id.is_(None)).all()
        )
        assert unprocessed_cels
        assert len(unprocessed_cels) == 12
        assert all(
            cel.call_log_id is None and cel.linkedid == '1375994780.1'
            for cel in unprocessed_cels
        )
