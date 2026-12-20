import pytest
import requests
from backend.app.services import sender_checks as service


@pytest.mark.parametrize('number', ['+593991234567', '+14155552671'])
def test_international(number):
    result = service.phone_checks(number)
    assert result['possible'] is True
    assert result['valid'] is True
    assert result['normalized_number'] == number
    assert result['reputation'] == 'unavailable'


@pytest.mark.parametrize('number', ['0991234567', None, '+abc'])
def test_missing_or_invalid(number):
    assert service.phone_checks(number)['format_valid'] is False


def test_disabled(monkeypatch):
    monkeypatch.delenv('PHISLENS_DNS_ENABLED', raising=False)
    assert service.email_checks('a@example.com')['technical_checks']['status'] == 'unavailable'


@pytest.mark.parametrize('rcode,records,finding', [(3, [], 'nonexistent'), (0, [], 'no_records'),
    (0, [{'type': 15, 'data': '10 mail.example.com.'}], 'present')])
def test_dns(monkeypatch, rcode, records, finding):
    monkeypatch.setenv('PHISLENS_DNS_ENABLED', 'true')
    class Response:
        status_code = 200
        def json(self):
            return {'Status': rcode, 'Answer': records}
    monkeypatch.setattr(service.requests, 'get', lambda *a, **kw: Response())
    assert service.email_checks('a@example.com')['technical_checks']['checks']['mx']['finding'] == finding


def test_dns_failure(monkeypatch):
    monkeypatch.setenv('PHISLENS_DNS_ENABLED', 'true')
    def fail(*a, **kw):
        raise requests.Timeout()
    monkeypatch.setattr(service.requests, 'get', fail)
    result = service.email_checks('a@example.com')
    assert result['technical_checks']['status'] == 'partial'
    assert result['technical_checks']['checks']['mx']['status'] == 'error'


def test_country_and_unknown_line():
    assert service.phone_checks('+593991234567')['country_name'] == 'Ecuador'
    result = service.phone_checks('+593123')
    assert result['line_type'] == 'UNKNOWN'
    assert result['valid'] is False
    assert service.phone_checks('0991234567')['country'] is None
    assert service.phone_checks('0991234567')['possible'] is None


@pytest.mark.parametrize('address,expected', [('a@example.com', 'no_signals_identified'),
    ('a@examp1e.com', 'suspicious_signals'), ('a@mail.example.com', 'no_signals_identified'),
    ('a..b@example.com', 'suspicious_signals'), (None, 'insufficient_information')])
def test_email_assessment(monkeypatch, address, expected):
    monkeypatch.setenv('PHISLENS_TRUSTED_DOMAINS', 'example.com')
    monkeypatch.setenv('PHISLENS_DNS_ENABLED', 'false')
    result = service.email_checks(address)
    assert result['assessment'] == expected
    assert 'checks' not in result['technical_checks']


def test_no_mx_is_warning_not_phishing(monkeypatch):
    monkeypatch.setattr(service, 'dns_checks', lambda d: {'status': 'completed', 'checks': {
        'mx': {'status': 'completed', 'finding': 'no_records', 'records': []}}})
    result = service.email_checks('a@example.com')
    assert any('MX' in s and 'no una confirmación' in s for s in result['suspicious_signals'])
    assert result['identity_or_reputation'] == 'unknown'


def test_dns_http_failure(monkeypatch):
    monkeypatch.setenv('PHISLENS_DNS_ENABLED', 'true')
    class Response:
        status_code = 503
    monkeypatch.setattr(service.requests, 'get', lambda *a, **kw: Response())
    result = service.email_checks('a@example.com')
    assert all(c['status'] == 'error' for c in result['technical_checks']['checks'].values())
    assert not result['suspicious_signals']


@pytest.mark.parametrize('payload', [None, [], {'Status': 0, 'Answer': [None]}, {'Status': 0, 'Answer': None}])
def test_malformed_dns_does_not_break_analysis(monkeypatch, payload):
    monkeypatch.setenv('PHISLENS_DNS_ENABLED', 'true')
    class Response:
        status_code = 200
        def json(self):
            return payload
    monkeypatch.setattr(service.requests, 'get', lambda *a, **kw: Response())
    result = service.email_checks('a@example.com')
    assert result['technical_checks']['status'] == 'partial'
    assert all(c['status'] == 'error' for c in result['technical_checks']['checks'].values())
