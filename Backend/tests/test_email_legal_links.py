"""The e-mails' legal links lead to the pages that exist.

Was: the footer of the referral invitation and the password reset e-mail
linked to two .html pages for the privacy policy and the terms, which do not
exist and answer 404. The app's pages are /privacy and /terms (src/App.tsx,
components/Legal/LegalPages).
Now: both footers link to https://lugn-trygg.vercel.app/privacy and /terms,
the same base as the other links in the e-mails, and no .html legal link is
left in the e-mail service.
"""
from pathlib import Path
from unittest.mock import Mock

import pytest

from src.services.email_service import EmailService

BASE = 'https://lugn-trygg.vercel.app'
SOURCE = Path(__file__).resolve().parents[1] / 'src' / 'services' / 'email_service.py'
# The old file names, built here so that a search of the repository for them
# finds nothing, this test included.
OLD_PAGES = tuple(f'{name}.html' for name in ('privacy-policy', 'terms-of-service'))


def _service():
    service = EmailService.__new__(EmailService)
    service.client = Mock()
    service.client.Emails.send.return_value = {'id': 'email-1'}
    service.from_email = 'noreply@lugn-trygg.se'
    service.from_name = 'Lugn & Trygg'
    service.enabled = True
    return service


def _sent_html(service):
    return service.client.Emails.send.call_args.args[0]['html']


@pytest.mark.parametrize('send', [
    lambda s: s.send_referral_invitation('a@example.test', 'Sara', 'CODE1', f'{BASE}/register?ref=CODE1'),
    lambda s: s.send_password_reset_email('a@example.test', 'token', f'{BASE}/reset-password?token=t'),
], ids=['referral invitation', 'password reset'])
def test_the_footer_links_to_the_privacy_and_terms_pages(send):
    service = _service()

    send(service)

    html = _sent_html(service)
    assert f'href="{BASE}/privacy"' in html
    assert f'href="{BASE}/terms"' in html
    for old in OLD_PAGES:
        assert old not in html


def test_no_e_mail_links_to_the_old_html_pages():
    text = SOURCE.read_text(encoding='utf-8')

    for old in OLD_PAGES:
        assert old not in text
