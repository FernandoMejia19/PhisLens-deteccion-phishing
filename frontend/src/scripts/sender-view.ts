import type { LegacySender, Phone } from "./contracts";

// Extracted addresses and DNS records are rendered as text, never HTML.
export function renderSender(sender: LegacySender): HTMLElement {
  const panel = document.createElement('article');
  panel.className = 'structured-card sender-analysis'; panel.id = 'sender-analysis';
  const phone = sender.kind === "whatsapp" || sender.kind === "sms";
  const heading = document.createElement('h3');
  heading.textContent = phone ? 'Análisis del número telefónico' : 'Análisis del remitente'; panel.append(heading);
  const row = (label: string, value: unknown, state = 'info') => {
    const p = document.createElement('p'); p.dataset.state = state;
    const strong = document.createElement('strong'); strong.textContent = `${label}: `;
    p.append(strong, document.createTextNode(value == null || value === '' ? 'No determinado' : String(value))); panel.append(p);
  };
  const boolean = (v: unknown) => v == null ? 'No determinado' : v ? 'Sí' : 'No';
  const phoneRows = (value: Phone) => {
    row('Número detectado', value.original_number);
    row('Prefijo internacional', value.prefix);
    row('País o región probable', value.country_name || value.country);
    row('Formato internacional (E.164)', value.normalized_number);
    row('Número posible por longitud y estructura', boolean(value.possible));
    row('Válido según metadatos', boolean(value.valid));
    const types: Record<string, string> = { MOBILE: 'Móvil', FIXED_LINE: 'Línea fija', FIXED_LINE_OR_MOBILE: 'Fija o móvil', TOLL_FREE: 'Gratuito', PREMIUM_RATE: 'Tarifa especial', VOIP: 'VoIP' };
    row('Tipo de línea', types[value.line_type ?? ""] || 'No determinado');
  };
  if (phone) {
    phoneRows(sender);
    for (const candidate of sender.candidates || []) {
      row('Número adicional', 'Sin atribución a un remitente único', 'unavailable'); phoneRows(candidate);
    }
    row('Alcance', 'El país corresponde al plan de numeración, no a la ubicación física actual. No se verifica titular ni reputación.');
  } else {
    row('Dirección detectada', sender.email); row('Dominio', sender.domain);
    row('Sintaxis', !sender.email ? 'No determinado' : sender.format_valid ? 'Válida' : 'No válida', sender.email && !sender.format_valid ? 'warning' : 'info');
    const assessment: Record<string, string> = { suspicious_signals: 'Señales sospechosas detectadas', no_signals_identified: 'Sin señales sospechosas identificadas en las comprobaciones realizadas', insufficient_information: 'Información insuficiente' };
    row('Resultado del remitente', assessment[sender.assessment ?? ""] || 'Información insuficiente', sender.suspicious_signals?.length ? 'warning' : 'info');
    const dns = sender.technical_checks || {};
    row('Análisis DNS', dns.status === 'completed' ? 'Consulta completada' : ['partial', 'error'].includes(dns.status ?? "") ? 'Error o servicio externo no disponible' : 'Análisis DNS no realizado', dns.status === 'completed' ? 'info' : 'unavailable');
    const findings: Record<string, string> = { present: 'Registros encontrados', no_records: 'Sin registros encontrados', nonexistent: 'Dominio consultado inexistente (NXDOMAIN)' };
    for (const [key, label] of [['resolution', 'DNS (A)'], ['mx', 'MX'], ['spf', 'SPF'], ['dmarc', 'DMARC']]) {
      const check = dns.checks?.[key];
      row(label, !check ? 'No consultado' : check.status === 'error' ? 'Error de consulta; resultado desconocido' : findings[check.finding ?? ""] || 'No determinado', !check || check.status === 'error' ? 'unavailable' : check.finding === 'present' ? 'info' : 'warning');
      if (check?.records?.length) row(`Registros ${label}`, check.records.join('; '));
    }
    for (const signal of sender.suspicious_signals || []) row('Señal para revisar', signal, 'warning');
  }
  for (const warning of sender.warnings || []) row('Limitación', warning, 'unavailable');
  return panel;
}
