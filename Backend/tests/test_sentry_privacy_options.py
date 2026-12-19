"""Sentry boots on the installed SDK and collects no more than before.

Was: init_sentry passed send_default_pii, include_local_variables,
profiles_sample_rate, enable_tracing and FlaskIntegration(transaction_style=),
all removed in sentry-sdk 3. sentry_sdk.init raised TypeError, init_sentry
turned that into RuntimeError in production, and the backend refused to boot.
sentry-sdk 3 also replaced send_default_pii with data_collection, whose
defaults collect user identity, request bodies, headers, cookies, query
strings and frame variables, and its LoggingIntegration(level=...) now ships
every log line at that level to Sentry as a log.
Now: the options init_sentry builds are accepted by a real client of the
installed SDK. data_collection turns every category off except the source
lines around a frame, which are code, as before. Sentry Logs are off;
breadcrumbs from INFO and events from ERROR stay as they were. An error raised
during a request reaches Sentry without frame variables, headers, cookies,
query string, body or IP, and with only the anonymous user id.
"""
import logging
from contextlib import contextmanager

import pytest
import sentry_sdk
from flask import Flask
from sentry_sdk.integrations.logging import LoggingIntegration
from sentry_sdk.transport import Transport

from src.monitoring import sentry_config

NOTE = 'Jag har inte sovit på tre nätter'
USER_ID = 'anon-user-123'

MOST_RESTRICTIVE = {
    'user_info': False,
    'cookies': {'mode': 'off'},
    'http_headers': {'request': {'mode': 'off'}},
    'http_bodies': [],
    'url_query_params': {'mode': 'off'},
    'graphql': {'document': False, 'variables': False},
    'gen_ai': {'inputs': False, 'outputs': False},
    'mcp': {'inputs': False, 'outputs': False},
    'database_query_data': False,
    'queues': False,
    'stack_frame_variables': False,
    'frame_context_lines': 5,
}


class CapturingTransport(Transport):
    def __init__(self, options=None):
        super().__init__(options)
        self.events = []

    def capture_envelope(self, envelope):
        event = envelope.get_event()
        if event is not None:
            self.events.append(event)


@pytest.fixture
def init_options(monkeypatch):
    """The keyword arguments init_sentry hands to sentry_sdk.init."""
    options = {}
    monkeypatch.setenv('SENTRY_DSN', 'https://key@o0.ingest.sentry.io/0')
    monkeypatch.setenv('SENTRY_PROFILES_SAMPLE_RATE', '0')
    monkeypatch.setattr(sentry_config.sentry_sdk, 'init', lambda **kwargs: options.update(kwargs))
    assert sentry_config.init_sentry() is True
    return options


def make_client(options, transport):
    """A real client of the installed SDK with the options init_sentry builds.

    Auto-enabling integrations stay off: they patch libraries the test suite
    replaces with mocks (redis), and they are not what these tests check.
    """
    return sentry_sdk.Client(**{**options, 'transport': transport, 'auto_enabling_integrations': False})


@contextmanager
def active_client(options):
    """A real client of the installed SDK, built from `options`, made current."""
    transport = CapturingTransport()
    client = make_client(options, transport)
    scope = sentry_sdk.get_global_scope()
    previous = scope.client
    scope.set_client(client)
    try:
        yield transport
    finally:
        client.flush()
        scope.set_client(previous)
        client.close()


def test_init_options_are_accepted_by_the_installed_sdk(init_options):
    client = make_client(init_options, CapturingTransport())
    try:
        assert client.options['data_collection'] == MOST_RESTRICTIVE
    finally:
        client.close()


def test_data_collection_turns_every_personal_category_off(init_options):
    assert init_options['data_collection'] == MOST_RESTRICTIVE


def test_sentry_logs_are_off_and_breadcrumbs_and_error_events_stay(init_options):
    logging_integration = next(i for i in init_options['integrations'] if isinstance(i, LoggingIntegration))
    assert logging_integration._logs_handler is None
    assert logging_integration._breadcrumb_handler.level == logging.INFO
    assert logging_integration._event_handler.level == logging.ERROR


def test_an_error_during_a_request_reaches_sentry_without_private_data(init_options):
    app = Flask(__name__)
    app.config['PROPAGATE_EXCEPTIONS'] = False

    @app.post('/api/v1/mood/log')
    def log_mood():
        note = NOTE  # noqa: F841 - the local variable Sentry must not read
        sentry_config.set_user_context(user_id=USER_ID, email='person@example.com')
        raise RuntimeError('database unavailable')

    with active_client(init_options) as transport:
        response = app.test_client().post(
            '/api/v1/mood/log?note=' + NOTE,
            json={'note': NOTE},
            headers={'Authorization': 'Bearer secret', 'Cookie': 'session=abc', 'X-Forwarded-For': '203.0.113.45'},
        )

    assert response.status_code == 500
    assert len(transport.events) == 1
    event = transport.events[0]
    frames = [frame for value in event['exception']['values'] for frame in value['stacktrace']['frames']]
    assert frames and all('vars' not in frame for frame in frames)
    assert event['user'] == {'id': USER_ID}
    request = event.get('request', {})
    for field in ('headers', 'cookies', 'data', 'query_string'):
        assert not request.get(field), f'request.{field} was sent: {request.get(field)!r}'
    # The server's own name and port only; never the client's address.
    assert set(request.get('env', {})) <= {'SERVER_NAME', 'SERVER_PORT'}
    assert NOTE not in repr(event)
    assert 'secret' not in repr(event)
    assert '203.0.113' not in repr(event)


def test_capture_message_keeps_its_context_on_its_own_scope(init_options):
    with active_client(init_options) as transport:
        sentry_config.capture_message('retention stopped', 'warning', {'retention': {'users': 3}})
        sentry_sdk.capture_message('next event')

    first, second = transport.events
    assert first['contexts']['retention'] == {'users': 3}
    assert 'retention' not in second.get('contexts', {})


def test_capture_exception_keeps_its_context_on_its_own_scope(init_options):
    with active_client(init_options) as transport:
        try:
            raise ValueError('boom')
        except ValueError as error:
            sentry_config.capture_exception(error, {'job': {'name': 'retention'}})

    assert transport.events[0]['contexts']['job'] == {'name': 'retention'}


def test_start_span_names_the_span_and_its_operation(init_options):
    # Sample every span, so the SDK returns a real span rather than a no-op one.
    with active_client({**init_options, 'traces_sampler': lambda context: 1.0}):
        span = sentry_config.start_span('db.query', 'fetch user data')
        with span:
            assert span.name == 'fetch user data'
            assert span.get_attributes()['sentry.op'] == 'db.query'


def test_a_critical_telemetry_event_reaches_sentry_as_fatal_on_its_own_scope(init_options):
    from src.utils.telemetry import TelemetryLogger

    with active_client(init_options) as transport:
        TelemetryLogger().critical('crisis_escalation_exhausted', 'retries exhausted', attempts=5)
        sentry_sdk.capture_message('next event')

    # The logger.critical line also becomes an event through LoggingIntegration.
    by_message = {event.get('message'): event for event in transport.events}
    forwarded = by_message['[crisis_escalation_exhausted] retries exhausted']
    assert forwarded['level'] == 'fatal'
    assert forwarded['tags']['telemetry_event'] == 'crisis_escalation_exhausted'
    assert forwarded['extra']['attempts'] == '5'
    assert 'telemetry_event' not in by_message['next event'].get('tags', {})
