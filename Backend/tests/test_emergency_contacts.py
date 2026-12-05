"""People can name their own emergency contacts, and choose who is told in a crisis.

Was: the crisis escalation read users/{uid}.emergency_contacts and texted
every contact on high or critical risk unless the contact said otherwise,
but nothing let anyone add a contact, so the field was always empty. The
message said "Användaren" instead of who it was about.
Now: GET/PUT /api/v1/users/emergency-contacts keep up to three contacts
(name, phone, relation, notify). A contact is told automatically only when
its owner turned `notify` on (off by default), and the message names them.
"""
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from src.utils.emergency_contacts import (
    MAX_CONTACTS,
    EmergencyContactError,
    normalize_contacts,
)

# ── validation ───────────────────────────────────────────────────────────────

def test_a_swedish_number_is_stored_in_international_form():
    [contact] = normalize_contacts([{'name': ' Anna ', 'phone': '070-123 45 67', 'relation': 'Syster'}])
    assert contact['name'] == 'Anna'
    assert contact['phone'] == '+46701234567'
    assert contact['relation'] == 'Syster'
    assert contact['notify'] is False
    assert contact['id']


def test_an_international_number_is_kept():
    [contact] = normalize_contacts([{'name': 'Bo', 'phone': '+47 912 34 567', 'notify': True}])
    assert contact['phone'] == '+4791234567'
    assert contact['notify'] is True


def test_an_existing_id_is_kept_and_unknown_fields_are_dropped():
    [contact] = normalize_contacts([{'id': 'c1', 'name': 'Bo', 'phone': '0701234567', 'is_admin': True}])
    assert contact['id'] == 'c1'
    assert 'is_admin' not in contact


@pytest.mark.parametrize('contact, field', [
    ({'name': '', 'phone': '0701234567'}, 'name'),
    ({'name': 'A' * 61, 'phone': '0701234567'}, 'name'),
    ({'name': 'Anna', 'phone': '12'}, 'phone'),
    ({'name': 'Anna', 'phone': 'ring mig'}, 'phone'),
    ({'name': 'Anna', 'phone': '0701234567', 'relation': 'x' * 41}, 'relation'),
    ({'name': 'Anna', 'phone': '0701234567', 'notify': 'ja'}, 'notify'),
])
def test_an_invalid_contact_names_the_field(contact, field):
    with pytest.raises(EmergencyContactError) as error:
        normalize_contacts([contact])
    assert error.value.field == field


def test_at_most_three_contacts():
    contacts = [{'name': f'K{i}', 'phone': f'070123456{i}'} for i in range(MAX_CONTACTS + 1)]
    with pytest.raises(EmergencyContactError) as error:
        normalize_contacts(contacts)
    assert error.value.field == 'contacts'


# ── routes ───────────────────────────────────────────────────────────────────

@pytest.fixture
def users(mocker):
    store: dict = {}
    db = MagicMock()

    def document(uid):
        ref = MagicMock()
        ref.get.side_effect = lambda: MagicMock(exists=uid in store, to_dict=lambda: dict(store.get(uid, {})))
        ref.set.side_effect = lambda data, merge=False: store.setdefault(uid, {}).update(data)
        return ref
    db.collection.return_value.document.side_effect = document
    mocker.patch('src.routes.users_routes.db', db)
    return store


def test_no_contacts_yet(client, auth_headers, users):
    users['testuser1234567890ab'] = {'email': 'a@example.test'}
    response = client.get('/api/v1/users/emergency-contacts', headers=auth_headers)
    assert response.status_code == 200
    assert response.get_json()['data'] == {'contacts': []}


def test_saving_contacts_stores_them_normalized(client, auth_csrf_headers, users):
    users['testuser1234567890ab'] = {'email': 'a@example.test'}
    response = client.put('/api/v1/users/emergency-contacts', headers=auth_csrf_headers,
                          json={'contacts': [{'name': 'Anna', 'phone': '070-123 45 67', 'notify': True}]})

    assert response.status_code == 200
    saved = users['testuser1234567890ab']['emergency_contacts']
    assert saved[0]['phone'] == '+46701234567' and saved[0]['notify'] is True
    assert response.get_json()['data']['contacts'] == saved


def test_an_invalid_contact_is_refused_with_its_field(client, auth_csrf_headers, users):
    users['testuser1234567890ab'] = {}
    response = client.put('/api/v1/users/emergency-contacts', headers=auth_csrf_headers,
                          json={'contacts': [{'name': 'Anna', 'phone': 'abc'}]})
    assert response.status_code == 400
    body = response.get_json()
    assert body['error'] == 'INVALID_EMERGENCY_CONTACT'
    assert 'emergency_contacts' not in users['testuser1234567890ab']


# ── who is told ──────────────────────────────────────────────────────────────

@pytest.fixture
def service():
    from src.services.crisis_escalation import CrisisEscalationService

    svc = CrisisEscalationService.__new__(CrisisEscalationService)
    svc.twilio_client = MagicMock()
    svc.twilio_phone = '+46700000000'
    svc.sendgrid_client = None
    svc._twilio_create_message = MagicMock()
    return svc


def _alert():
    return SimpleNamespace(risk_level='critical', timestamp=datetime(2026, 12, 5, 10, 0, tzinfo=UTC),
                           detected_indicators=[])


@pytest.mark.asyncio
async def test_only_contacts_with_notify_on_are_texted(service):
    contacts = [
        {'name': 'Anna', 'phone': '+46700000001', 'notify': True},
        {'name': 'Bo', 'phone': '+46700000002'},
        {'name': 'Cia', 'phone': '+46700000003', 'notify': False},
    ]

    result = await service._notify_emergency_contacts(_alert(), contacts, user_name='Sara')

    assert result['sms_delivered'] == 1
    assert [c.kwargs['to'] for c in service._twilio_create_message.call_args_list] == ['+46700000001']


@pytest.mark.asyncio
async def test_the_message_says_who_it_is_about(service):
    await service._notify_emergency_contacts(
        _alert(), [{'name': 'Anna', 'phone': '+46700000001', 'notify': True}], user_name='Sara\nLind',
    )
    body = service._twilio_create_message.call_args.kwargs['body']
    assert 'Sara Lind' in body
    assert 'Användaren' not in body
