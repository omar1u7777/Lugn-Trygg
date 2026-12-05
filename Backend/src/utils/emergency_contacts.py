"""A person's own emergency contacts: validation and the stored shape.

Stored on users/{uid}.emergency_contacts as a list of
    {id, name, phone, relation, notify}
`notify` is the owner's choice to have the contact texted automatically when
the app detects an acute crisis (crisis_escalation.py); it is off unless the
owner turns it on. Contacts are third parties: never log their details.
"""
from __future__ import annotations

import re
import uuid
from typing import Any

MAX_CONTACTS = 3
MAX_NAME = 60
MAX_RELATION = 40
_PHONE_CHARS = re.compile(r'[\s\-().]')
_PHONE = re.compile(r'^\+[1-9]\d{7,14}$')


class EmergencyContactError(ValueError):
    """An invalid contact list; `field` names what is wrong."""

    def __init__(self, field: str, message: str):
        super().__init__(message)
        self.field = field


def _text(value: Any, field: str, limit: int, required: bool) -> str:
    text = ' '.join(str(value or '').split())
    if required and not text:
        raise EmergencyContactError(field, f'{field} is required')
    if len(text) > limit:
        raise EmergencyContactError(field, f'{field} is longer than {limit} characters')
    return text


def normalize_phone(value: Any) -> str:
    """+46701234567 from '070-123 45 67', '+46 70 123 45 67' or '0046701234567'."""
    phone = _PHONE_CHARS.sub('', str(value or ''))
    if phone.startswith('00'):
        phone = '+' + phone[2:]
    elif phone.startswith('0'):
        phone = '+46' + phone[1:]
    if not _PHONE.match(phone):
        raise EmergencyContactError('phone', 'phone is not a valid phone number')
    return phone


def normalize_contacts(raw: Any) -> list[dict[str, Any]]:
    if not isinstance(raw, list):
        raise EmergencyContactError('contacts', 'contacts must be a list')
    if len(raw) > MAX_CONTACTS:
        raise EmergencyContactError('contacts', f'at most {MAX_CONTACTS} contacts')

    contacts = []
    for item in raw:
        if not isinstance(item, dict):
            raise EmergencyContactError('contacts', 'each contact must be an object')
        notify = item.get('notify', False)
        if not isinstance(notify, bool):
            raise EmergencyContactError('notify', 'notify must be true or false')
        contact_id = str(item.get('id') or '')
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,64}', contact_id):
            contact_id = uuid.uuid4().hex
        contacts.append({
            'id': contact_id,
            'name': _text(item.get('name'), 'name', MAX_NAME, required=True),
            'phone': normalize_phone(item.get('phone')),
            'relation': _text(item.get('relation'), 'relation', MAX_RELATION, required=False),
            'notify': notify,
        })
    return contacts
