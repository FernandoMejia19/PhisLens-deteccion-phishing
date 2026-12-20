import pytest
import requests
from backend.app.services import url_reputation_service as service


def test_empty_and_multiple():
    assert service.inspect_text('Hola')['status'] == 'not_applicable'
    assert len(service.inspect_text('https://a.com/x https://b.com/y https://a.com/x')['items']) == 2


@pytest.mark.parametrize('url,feature', [('https://bit.ly/a', 'known_shortener'),
    ('https://8.8.8.8/a', 'ip_address'), ('https://xn--pple-43d.com', 'internationalized_domain_review')])
def test_features_not_verdicts(url, feature):
    result = service.inspect_url(url)
    assert feature in result['suspicious_features']
    assert result['reputation'] == 'not_queried'
    assert result['original_url'] == url


@pytest.mark.parametrize('url', ['http://127.0.0.1', 'http://192.168.1.1', 'file:///secret',
    'http://localhost', 'http://[::1]', 'https://user:pass@example.com', 'https: //example.com'])
def test_blocked(url):
    assert not service.inspect_url(url)['eligible']


def test_no_key(monkeypatch):
    monkeypatch.delenv('GOOGLE_SAFE_BROWSING_API_KEY', raising=False)
    assert service.lookup_urls(['https://example.com'], True)['items'][0]['reputation'] == 'unavailable'


@pytest.mark.parametrize('scenario,expected', [('empty','no_threat_found'), ('match','malicious'), ('timeout','error'), ('quota','error')])
def test_provider(monkeypatch, scenario, expected):
    monkeypatch.setenv('PHISLENS_SAFE_BROWSING_ENABLED', 'true')
    monkeypatch.setenv('GOOGLE_SAFE_BROWSING_API_KEY', 'unit-test-only')
    def post(url, **kw):
        assert url == 'https://safebrowsing.googleapis.com/v4/threatMatches:find'
        assert kw['allow_redirects'] is False
        assert kw['json']['threatInfo']['threatEntries'] == [{'url':'https://example.com'}]
        if scenario == 'timeout': raise requests.Timeout()
        class Response:
            status_code = 429 if scenario == 'quota' else 200
            def json(self):
                return {'matches':[{'threat':{'url':'https://example.com'}, 'threatType':'SOCIAL_ENGINEERING'}]} if scenario == 'match' else {}
        return Response()
    monkeypatch.setattr(service.requests, 'post', post)
    assert service.lookup_urls(['https://example.com'], True)['items'][0]['reputation'] == expected


def test_no_consent_no_network(monkeypatch):
    def fail(*a, **kw): raise AssertionError('network forbidden')
    monkeypatch.setattr(service.requests, 'post', fail)
    assert service.lookup_urls(['https://example.com'])['items'][0]['reputation'] == 'not_queried'


def test_reference_subdomain_and_similarity(monkeypatch):
    monkeypatch.setenv('PHISLENS_TRUSTED_DOMAINS', 'example.com')
    assert service.inspect_url('https://login.example.com')['subdomain'] == 'login'
    assert 'similar_to_configured_reference:example.com' in service.inspect_url('https://examp1e.com')['suspicious_features']


def test_endpoint_limits_and_no_configuration(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from backend.app.api.v1.endpoints.analyze import router
    app = FastAPI()
    app.include_router(router)
    monkeypatch.delenv('GOOGLE_SAFE_BROWSING_API_KEY', raising=False)
    with TestClient(app) as client:
        assert client.post('/analyze/urls', json={'urls':['https://example.com'] * 21}).status_code == 422
        result = client.post('/analyze/urls', json={'urls':['https://example.com'], 'consent':True})
        assert result.status_code == 200
        assert result.json()['items'][0]['reputation'] == 'unavailable'
