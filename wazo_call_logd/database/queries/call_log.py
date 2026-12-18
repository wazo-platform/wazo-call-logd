# Copyright 2017-2026 The Wazo Authors  (see the AUTHORS file)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import datetime as dt
from typing import Any, TypedDict

import sqlalchemy as sa
from sqlalchemy import and_, case, distinct, func, sql
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Query, joinedload, subqueryload

from wazo_call_logd.datatypes import CallDirection, CallStatus, OrderDirection

from ..models import CallLog, CallLogParticipant, Recording
from .base import BaseDAO

DEFAULT_CALL_STATUS = '__default_call_status'


# SQL mirror of the call_status computed by CDRSchema._compute_fields, so the
# list filter and the order-by ranking below stay consistent with the value
# actually serialized. Precedence there: blocked > voicemail > answered >
# unknown.
def _not_blocked():
    return sql.or_(CallLog.blocked.is_(False), CallLog.blocked.is_(None))


def _status_blocked():
    return CallLog.blocked.is_(True)


def _status_answered():
    return and_(CallLog.date_answer.isnot(None), _not_blocked())


def _status_voicemail():
    return and_(
        CallLog.reached_voicemail.is_(True),
        CallLog.date_answer.is_(None),
        _not_blocked(),
    )


def _status_unknown():
    return and_(
        CallLog.date_answer.is_(None),
        sql.or_(
            CallLog.reached_voicemail.is_(False),
            CallLog.reached_voicemail.is_(None),
        ),
        _not_blocked(),
    )


class ListParams(TypedDict, total=False):
    search: str
    order: str
    direction: OrderDirection
    limit: int
    offset: int
    distinct: str
    start: dt.datetime
    end: dt.datetime
    call_direction: CallDirection
    call_status: CallStatus
    id: int
    start_id: int
    cdr_ids: list[int]
    number: str
    tags: list[str]
    tenant_uuids: list[str]
    me_user_uuid: str
    user_uuids: list[str]
    terminal_user_uuids: list[str]
    recorded: bool
    requested_internal_extension: str


class CallLogDAO(BaseDAO):
    searched_columns = (
        CallLog.source_name,
        CallLog.source_exten,
        CallLog.destination_name,
        CallLog.destination_exten,
    )

    def get_by_id(self, cdr_id, tenant_uuids, user_uuids):
        with self.new_session() as session:
            query = session.query(CallLog).options(
                joinedload(CallLog.participants),
                joinedload(CallLog.recordings).selectinload(Recording.call_log),
                subqueryload(CallLog.source_participants),
                subqueryload(CallLog.destination_participants),
            )
            filters = {'tenant_uuids': tenant_uuids}
            if user_uuids:
                filters |= {'user_uuids': user_uuids}
            query = self._apply_filters(query, filters)
            query = query.filter(CallLog.id == cdr_id)
            cdr = query.one_or_none()
            if cdr:
                session.expunge_all()
                return cdr

    def find_all_in_period(self, params: ListParams):
        with self.new_session() as session:
            query = self._list_query(session, params)
            order_field = None
            if params.get('order'):
                if params['order'] == 'marshmallow_duration':
                    order_field = CallLog.date_end - CallLog.date_answer
                elif params['order'] == 'marshmallow_answered':
                    order_field = CallLog.date_answer
                elif params['order'] == 'marshmallow_call_status':
                    order_field = case(
                        (_status_blocked(), 2),
                        (_status_voicemail(), 3),
                        (_status_answered(), 4),
                        else_=1,
                    )
                else:
                    order_field = getattr(CallLog, params['order'])
            if params.get('direction') == 'desc':
                order_field = order_field.desc().nullslast()
            if params.get('direction') == 'asc':
                order_field = order_field.asc().nullsfirst()

            if order_field is not None:
                query = query.order_by(order_field)

            if params.get('limit'):
                query = query.limit(params['limit'])
            if params.get('offset'):
                query = query.offset(params['offset'])

            call_log_rows = query.all()

            if not call_log_rows:
                return []

            session.expunge_all()

            return call_log_rows

    def _list_query(self, session, params):
        distinct_ = params.get('distinct')
        if distinct_ == 'peer_exten':
            # TODO(pcm) use the most recent call log not the most recent id
            sub_query = (
                session.query(func.max(CallLogParticipant.call_log_id).label('max_id'))
                .group_by(CallLogParticipant.user_uuid, CallLogParticipant.peer_exten)
                .subquery()
            )

            query = session.query(CallLog).join(
                sub_query, and_(CallLog.id == sub_query.c.max_id)
            )
        else:
            query = session.query(CallLog)
        if requested_internal_exten := params.get('requested_internal_exten'):
            query = query.filter(
                CallLog.requested_internal_exten == requested_internal_exten
            )
        if requested_internal_context := params.get('requested_internal_context'):
            query = query.filter(
                CallLog.requested_internal_context == requested_internal_context
            )

        query = query.options(
            joinedload(CallLog.participants),
            joinedload(CallLog.recordings).selectinload(Recording.call_log),
            subqueryload(CallLog.source_participants),
            subqueryload(CallLog.destination_participants),
        )

        query = self._apply_user_filter(query, params)
        query = self._apply_filters(query, params)
        return query

    def count_in_period(self, params):
        with self.new_session() as session:
            query = session.query(CallLog)
            query = self._apply_user_filter(query, params)

            segregation_fields = ('tenant_uuids', 'me_user_uuid')
            count_params = {p: params.get(p) for p in segregation_fields}
            query = self._apply_filters(query, count_params)

            total = query.count()

            session.expunge_all()

            params.setdefault('call_status', DEFAULT_CALL_STATUS)
            subquery = self._list_query(session, params).subquery()
            filtered = session.query(func.count(distinct(subquery.c.id))).scalar()

        return {'total': total, 'filtered': filtered}

    def _apply_user_filter(self, query: Query, params: dict[str, Any]) -> Query:
        if me_user_uuid := params.get('me_user_uuid'):
            query = query.filter(
                CallLog.participants.any(
                    CallLogParticipant.user_uuid == str(me_user_uuid)
                )
            )
        return query

    def _apply_filters(self, query: Query, params: dict[str, Any]) -> Query:
        if start_date := params.get('start'):
            query = query.filter(CallLog.date >= start_date)
        if end_date := params.get('end'):
            query = query.filter(CallLog.date < end_date)

        if call_direction := params.get('call_direction'):
            query = query.filter(CallLog.direction == call_direction)

        if cdr_ids := params.get('cdr_ids'):
            query = query.filter(CallLog.id.in_(cdr_ids))

        if call_log_id := params.get('id'):
            query = query.filter(CallLog.id == call_log_id)

        if search := params.get('search'):
            filters = (
                sql.cast(column, sa.String).ilike(f'%{search}%')
                for column in self.searched_columns
            )
            query = query.filter(sql.or_(*filters))

        if number := params.get('number'):
            filters = (
                sql.cast(column, sa.String).like(f"{number.replace('_', '%')}")
                for column in [
                    CallLog.source_exten,
                    CallLog.destination_exten,
                ]
            )
            query = query.filter(sql.or_(*filters))

        for tag in params.get('tags', []):
            query = query.filter(
                CallLog.participants.any(
                    CallLogParticipant.tags.contains(sql.cast([tag], ARRAY(sa.String)))
                )
            )

        if tenant_uuids := params.get('tenant_uuids'):
            query = query.filter(
                CallLog.tenant_uuid.in_(str(uuid) for uuid in tenant_uuids)
            )

        if me_user_uuid := params.get('me_user_uuid'):
            query = query.filter(
                CallLog.participants.any(
                    CallLogParticipant.user_uuid == str(me_user_uuid)
                )
            )

        if user_uuids := params.get('user_uuids'):
            filters = (
                CallLog.participants.any(CallLogParticipant.user_uuid == str(user_uuid))
                for user_uuid in user_uuids
            )
            query = query.filter(sql.or_(*filters))

        if terminal_user_uuids := params.get('terminal_user_uuids'):
            # consider only source participant
            # and destination participant(first 'destination' participant to have answered)
            # NOTE(clanglois): if no participant has answered, destination participant is
            # an arbitrary 'destination' participant based on uuid ordering
            filters = sql.or_(
                (
                    CallLog.source_participants.any(
                        CallLogParticipant.user_uuid.in_(
                            str(terminal_user_uuid)
                            for terminal_user_uuid in terminal_user_uuids
                        )
                    )
                ),
                (
                    CallLog.destination_user_uuid
                    == sql.any_(
                        sql.cast(
                            [
                                str(terminal_user_uuid)
                                for terminal_user_uuid in terminal_user_uuids
                            ],
                            ARRAY(UUID),
                        )
                    )
                ),
            )
            query = query.filter(filters)

        if start_id := params.get('start_id'):
            query = query.filter(CallLog.id >= start_id)

        if (recorded := params.get('recorded')) is not None:
            if recorded:
                query = query.filter(CallLog.recordings.any())
            else:
                query = query.filter(~CallLog.recordings.any())

        if conversation_id := params.get('conversation_id'):
            query = query.filter(CallLog.conversation_id == conversation_id)

        if call_status := params.get('call_status'):
            if call_status == CallStatus.ANSWERED:
                query = query.filter(_status_answered())
            elif call_status == CallStatus.BLOCKED:
                query = query.filter(_status_blocked())
            elif call_status == CallStatus.VOICEMAIL:
                query = query.filter(_status_voicemail())
            elif call_status == CallStatus.UNKNOWN:
                query = query.filter(_status_unknown())
            elif call_status == DEFAULT_CALL_STATUS:
                query = query.filter(_not_blocked())

        return query

    def create_from_list(self, call_logs):
        if not call_logs:
            return

        with self.new_session() as session:
            unlinked = self._find_unlinked_recordings(session, call_logs)
            for call_log in call_logs:
                for recording in call_log.recordings:
                    recording.tenant_uuid = call_log.tenant_uuid
                # NOTE: a recording that outlived its call log is linked back as
                # stored; its uuid comes from its file name
                call_log.recordings = [
                    unlinked.get(recording.uuid, recording)
                    for recording in call_log.recordings
                ]
                session.add(call_log)
                session.flush()
                # NOTE(fblackburn): fetch relationship before expunge_all
                call_log.recordings
                call_log.source_participants
                call_log.destination_participants
            session.expunge_all()

    def _find_unlinked_recordings(self, session, call_logs):
        uuids = [
            recording.uuid
            for call_log in call_logs
            for recording in call_log.recordings
            if recording.uuid
        ]
        if not uuids:
            return {}
        query = (
            session.query(Recording)
            .filter(Recording.uuid.in_(uuids))
            .filter(Recording.call_log_id.is_(None))
        )
        return {recording.uuid: recording for recording in query}

    def delete_from_list(self, call_log_ids):
        with self.new_session() as session:
            query = session.query(CallLog)
            query = query.filter(CallLog.id.in_(call_log_ids))
            query.delete(synchronize_session=False)

    def delete(self, older=None) -> list[int]:
        with self.new_session() as session:
            query = session.query(CallLog)
            if older:
                query = query.filter(CallLog.date >= older)
            matched_rows = query.with_entities(CallLog.id).all()
            query.delete()
            return [_id for (_id,) in matched_rows]
