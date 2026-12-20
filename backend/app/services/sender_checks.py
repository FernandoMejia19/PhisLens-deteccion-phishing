"""Comprobaciones independientes; DNS opcional, sin consultar reputación."""
import os
import re
from difflib import SequenceMatcher
import phonenumbers
from phonenumbers import geocoder
import requests


def dns_checks(domain):
    if os.getenv('PHISLENS_DNS_ENABLED', 'false').lower() != 'true':
        return {'status': 'unavailable', 'reason': 'Consulta DNS externa desactivada.'}
    results = {}
    for label, name, kind, code in [('resolution', domain, 'A', 1), ('mx', domain, 'MX', 15),
                                    ('spf', domain, 'TXT', 16), ('dmarc', '_dmarc.' + domain, 'TXT', 16)]:
        try:
            response = requests.get('https://dns.google/resolve', params={
                'name': name, 'type': kind, 'edns_client_subnet': '0.0.0.0/0'},
                timeout=2, allow_redirects=False)
            if response.status_code != 200:
                raise ValueError('dns_http_error')
            data = response.json()
            if not isinstance(data, dict) or not isinstance(data.get('Answer', []), list):
                raise ValueError('dns_invalid_payload')
            rcode = data.get('Status')
            if rcode not in (0, 3) or data.get('TC'):
                raise ValueError('dns_response_error')
            answers = data.get('Answer', [])
            if any(not isinstance(a, dict) or not isinstance(a.get('data'), str) for a in answers):
                raise ValueError('dns_invalid_records')
            records = [a['data'] for a in answers if a.get('type') == code]
            if label in ('spf', 'dmarc'):
                prefix = 'v=spf1' if label == 'spf' else 'v=DMARC1'
                records = [r for r in records if r.replace('"', '').startswith(prefix)]
            results[label] = {'status': 'completed', 'dns_rcode': rcode,
                              'finding': 'nonexistent' if rcode == 3 else 'present' if records else 'no_records',
                              'records': records}
        except (requests.RequestException, ValueError, KeyError, TypeError):
            results[label] = {'status': 'error', 'reason': 'No se pudo completar la consulta DNS.'}
    return {'status': 'partial' if any(v['status'] == 'error' for v in results.values()) else 'completed',
            'provider': 'Google Public DNS', 'checks': results}


def email_checks(address):
    result = {'email': address, 'format_valid': False, 'domain': None,
              'status': 'partial', 'reputation': 'unavailable', 'identity_or_reputation': 'unknown',
              'warnings': ['DNS describe el dominio; no autentica este mensaje. Una captura no verifica SPF/DKIM.',
                           'La ausencia de registros no demuestra phishing.']}
    try:
        local, domain = (address or '').rsplit('@', 1)
        domain = domain.encode('idna').decode('ascii').lower()
        valid = bool(re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}", local))
        valid = valid and not local.startswith('.') and not local.endswith('.') and '..' not in local
        valid = valid and len(domain) <= 253 and '.' in domain and all(
            re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', part) for part in domain.split('.'))
        if valid:
            result.update(local_part=local, domain=domain, format_valid=True)
            result['technical_checks'] = dns_checks(domain)
            result['status'] = 'completed' if result['technical_checks']['status'] == 'completed' else 'partial'
    except (ValueError, UnicodeError):
        pass
    result.setdefault('technical_checks', {'status': 'not_applicable'})
    signals = []
    if address and not result['format_valid']:
        signals.append('La dirección no cumple la sintaxis admitida; puede ser un error de transcripción.')
    domain = result['domain']
    if domain:
        trusted = []
        for value in os.getenv('PHISLENS_TRUSTED_DOMAINS', '').split(','):
            try:
                reference = value.strip().encode('idna').decode('ascii').lower()
                if '.' in reference and re.fullmatch(r'[a-z0-9.-]+', reference):
                    trusted.append(reference)
            except UnicodeError:
                continue
        if not any(domain == ref or domain.endswith('.' + ref) for ref in trusted):
            for ref in trusted:
                if SequenceMatcher(None, domain, ref).ratio() >= .85:
                    signals.append(f'El dominio se parece a {ref}, referencia configurada, pero es distinto. Posible error tipográfico o imitación; no demuestra suplantación.')
        if any(part.startswith('xn--') for part in domain.split('.')):
            signals.append('Dominio internacionalizado (IDNA): revisar su escritura visual; puede ser legítimo.')
        for name, check in result['technical_checks'].get('checks', {}).items():
            if name in ('mx', 'spf', 'dmarc') and check.get('finding') in ('no_records', 'nonexistent'):
                signals.append(f'{name.upper()}: no se encontraron registros en la consulta. Es una limitación de configuración, no una confirmación de phishing.')
    result['suspicious_signals'] = signals
    result['assessment'] = ('suspicious_signals' if signals else 'insufficient_information'
                            if not result['format_valid'] else 'no_signals_identified')
    return result


def phone_checks(number):
    result = {'phone': number, 'original_number': number, 'status': 'partial',
              'format_valid': False, 'possible': None, 'valid': None, 'country': None,
              'reputation': 'unavailable', 'identity_or_reputation': 'unknown',
              'warnings': ['Los metadatos no identifican propietario, operador actual ni ubicación exacta.']}
    if not number:
        result['status'] = 'unavailable'
        return result
    if not str(number).strip().startswith('+'):
        result['warnings'].append('Falta prefijo internacional: no se presupone un país.')
        return result
    try:
        parsed = phonenumbers.parse(number, None)
        possible = phonenumbers.is_possible_number(parsed)
        valid = phonenumbers.is_valid_number(parsed)
        result.update(status='completed', possible=possible, valid=valid, format_valid=valid,
                      normalized_number=phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164),
                      prefix='+' + str(parsed.country_code), country_code=parsed.country_code,
                      country=phonenumbers.region_code_for_number(parsed),
                      country_name=geocoder.country_name_for_number(parsed, 'es') or None,
                      line_type=phonenumbers.PhoneNumberType.to_string(phonenumbers.number_type(parsed)))
    except phonenumbers.NumberParseException:
        result.update(status='completed', possible=False, valid=False)
    return result
