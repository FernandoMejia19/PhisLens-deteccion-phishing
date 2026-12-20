"""URL inspection and opt-in Safe Browsing lookup. Never fetch target URLs."""
import ipaddress
import os
import re
from difflib import SequenceMatcher
from datetime import datetime, timezone
from urllib.parse import urlsplit

import requests

NOTICE = 'Sin detecciones conocidas no significa seguro. Puede haber falsos positivos y negativos.'
SHORTENERS = {'bit.ly', 't.co', 'tinyurl.com', 'goo.gl', 'is.gd', 'ow.ly'}


def inspect_url(original):
    item = dict(original_url=original, domain=None, protocol=None, path=None,
                subdomain=None, suspicious_features=[], source=None, status='not_queried',
                reputation='not_queried', limitations=[NOTICE], eligible=False)
    try:
        if len(original) > 2048 or re.search(r'[\s\\\x00-\x1f]', original):
            raise ValueError()
        value = 'https://' + original if original.lower().startswith('www.') else original
        parsed = urlsplit(value)
        host = (parsed.hostname or '').encode('idna').decode('ascii').lower()
        if parsed.scheme not in ('http', 'https') or not host or parsed.username or parsed.password:
            raise ValueError()
        if parsed.port not in (None, 80, 443):
            raise ValueError()
        item.update(domain=host, protocol=parsed.scheme, path=parsed.path, query_url=value)
        try:
            ip = ipaddress.ip_address(host)
            item['suspicious_features'].append('ip_address')
            if not ip.is_global:
                raise ValueError()
        except ValueError:
            if ':' in host or re.fullmatch(r'[\d.]+', host):
                raise ValueError()
            if '.' not in host or host.endswith(('.localhost', '.local', '.internal', '.test', '.invalid')):
                raise ValueError()
            if not all(re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', p) for p in host.split('.')):
                raise ValueError()
        if host in SHORTENERS:
            item['suspicious_features'].append('known_shortener')
        if 'xn--' in host:
            item['suspicious_features'].append('internationalized_domain_review')
        references = [r.strip().lower() for r in os.getenv('PHISLENS_TRUSTED_DOMAINS', '').split(',') if r.strip()]
        for reference in references:
            if host == reference:
                item['subdomain'] = ''
            elif host.endswith('.' + reference):
                item['subdomain'] = host[:-(len(reference) + 1)]
            elif SequenceMatcher(None, host, reference).ratio() >= .85:
                item['suspicious_features'].append('similar_to_configured_reference:' + reference)
        item['limitations'].append('Subdominio y similitud no determinados sin una referencia confiable/PSL; las características no prueban fraude.')
        item['eligible'] = True
    except (ValueError, UnicodeError):
        item['limitations'].append('URL ambigua, interna o no admitida; requiere revisión y no se consulta.')
    return item


def inspect_text(text):
    # Read confirmed content; do not reuse URLs from an earlier OCR revision.
    values = list(dict.fromkeys(re.findall(r'(?i)(?:https?://|www\.)[^\s<>"\u201d]+', text)))
    return {'status': 'partial' if values else 'not_applicable',
            'items': [inspect_url(v) for v in values]}


def lookup_urls(urls, consent=False):
    items = [inspect_url(v) for v in dict.fromkeys(urls)]
    key = os.getenv('GOOGLE_SAFE_BROWSING_API_KEY', '')
    enabled = os.getenv('PHISLENS_SAFE_BROWSING_ENABLED', 'false').lower() == 'true'
    eligible = [i for i in items if i['eligible']]
    if not consent:
        return {'status': 'partial', 'items': items}
    if not enabled or not key:
        for item in eligible:
            item.update(status='unavailable', reputation='unavailable')
        return {'status': 'unavailable', 'items': items}
    if not eligible:
        return {'status': 'partial', 'items': items}
    try:
        response = requests.post('https://safebrowsing.googleapis.com/v4/threatMatches:find',
            params={'key': key}, json={'client': {'clientId': 'phislens', 'clientVersion': '1.0'},
            'threatInfo': {'threatTypes': ['MALWARE', 'SOCIAL_ENGINEERING', 'UNWANTED_SOFTWARE'],
                           'platformTypes': ['ANY_PLATFORM'], 'threatEntryTypes': ['URL'],
                           'threatEntries': [{'url': i['query_url']} for i in eligible]}},
            timeout=(3, 5), allow_redirects=False)
        if response.status_code != 200:
            raise ValueError('quota' if response.status_code == 429 else 'provider_error')
        data = response.json()
        if not isinstance(data, dict) or not isinstance(data.get('matches', []), list):
            raise ValueError('invalid_response')
        matches = data.get('matches', [])
        for match in matches:
            if not isinstance(match, dict) or not isinstance(match.get('threat'), dict) or not match.get('threatType') or not match['threat'].get('url'):
                raise ValueError('invalid_response')
        for item in eligible:
            threats = [m['threatType'] for m in matches if m['threat']['url'] == item['query_url']]
            item.update(source='Google Safe Browsing', status='completed',
                reputation='malicious' if threats else 'no_threat_found', threat_types=threats,
                checked_at=datetime.now(timezone.utc).isoformat())
    except (requests.RequestException, ValueError, TypeError, KeyError):
        for item in eligible:
            item.update(status='error', reputation='error', source='Google Safe Browsing',
                        error='Consulta fallida o cuota agotada; no hay conclusión de reputación.')
    return {'status': 'partial' if any(i['status'] != 'completed' for i in items) else 'completed', 'items': items}
