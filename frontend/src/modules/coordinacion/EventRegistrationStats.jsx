import { useEffect, useState } from 'react';
import api from '../../shared/api/client.js';
import { errorMessage } from '../../shared/portal/PortalContext.jsx';
import { usePortalRoute } from '../../shared/portal/PortalLayout.jsx';
import { dateLabel, today } from '../../shared/portal/data.js';
import { download, Empty, Field, Panel, Skeleton, Table } from '../../shared/portal/ui.jsx';

const endpoint = '/admin/reportes/inscripciones-incubadora';
const emptyFilters = { evento: '', genero: '', carrera: '' };
const monthFormatter = new Intl.DateTimeFormat('es-MX', { month: 'long', year: 'numeric', timeZone: 'UTC' });
const monthNameFormatter = new Intl.DateTimeFormat('es-MX', { month: 'long', timeZone: 'UTC' });
const monthsOfYear = Array.from({ length: 12 }, (_, index) => {
  const value = String(index + 1).padStart(2, '0');
  const label = monthNameFormatter.format(new Date(Date.UTC(2000, index, 1)));
  return { value, label };
});
const monthLabel = month => month ? monthFormatter.format(new Date(`${month}-01T00:00:00Z`)) : 'Sin fecha de inscripción';

function CountChart({ title, items }) {
  const max = items.reduce((largest, item) => Math.max(largest, item.count), 1);
  return <Panel title={title}>
    {items.length ? items.map(({ id, label, count }) => <div key={id} className="chart-row">
      <div className="row between"><span>{label}</span><strong>{count}</strong></div>
      <meter min={0} max={max} value={count} aria-label={`${label}, ${count} inscripciones`} />
    </div>) : <Empty>Sin inscripciones para graficar.</Empty>}
  </Panel>;
}

function ReportCharts({ rows, month }) {
  const months = new Map();
  const events = new Map();
  let count = 0;
  for (const row of rows) {
    if (row.mes) months.set(row.mes, (months.get(row.mes) || 0) + row.inscripciones);
    const previous = events.get(row.evento_id);
    events.set(row.evento_id, {
      id: row.evento_id,
      label: `${row.evento} · ${dateLabel(row.fecha_evento)}`,
      count: (previous?.count || 0) + row.inscripciones,
    });
    count += row.inscripciones;
  }
  return <>
    <p role="status"><strong>{count}</strong> inscripciones confirmadas en <strong>{events.size}</strong> eventos.</p>
    <div className={month ? undefined : 'two-columns'}>
      {!month && <CountChart title="Inscripciones por mes" items={[...months].map(([id, count]) => ({ id, count, label: monthLabel(id) }))} />}
      <CountChart title={month ? `Inscripciones por evento · ${monthLabel(month)}` : 'Inscripciones por evento'}
        items={[...events.values()].sort((a, b) => b.count - a.count || a.label.localeCompare(b.label, 'es'))} />
    </div>
    <Panel title="Desglose por mes y evento">
      <Table headings={['Mes de inscripción', 'Evento', 'Fecha del evento', 'Inscripciones confirmadas']} empty={!rows.length}>
        {rows.map(row => <tr key={`${row.evento_id}-${row.mes}`}>
          <td>{monthLabel(row.mes)}</td><td>{row.evento}</td>
          <td>{dateLabel(row.fecha_evento)}</td><td>{row.inscripciones}</td>
        </tr>)}
      </Table>
    </Panel>
  </>;
}

export function EventRegistrationStats() {
  const { preview } = usePortalRoute();
  const [filters, setFilters] = useState(emptyFilters);
  const [state, setState] = useState(null);
  const currentYear = today().slice(0, 4);
  const [month, setMonth] = useState('');
  const [year, setYear] = useState(currentYear);
  const [options, setOptions] = useState({ eventos: [], generos: [], carreras: [], anios: [] });
  const [attempt, setAttempt] = useState(0);
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState('');
  const selectedMonth = month ? `${year}-${month}` : '';
  const years = [...new Set([currentYear, ...options.anios])].sort().reverse();
  const query = new URLSearchParams(Object.entries({ ...filters, mes: selectedMonth }).filter(([, value]) => value)).toString();
  const current = state?.query === query && state.attempt === attempt ? state : null;

  useEffect(() => {
    if (preview) return;
    const abort = new AbortController();
    api.get(`${endpoint}?${query}`, { signal: abort.signal }).then(({ data }) => {
      if (abort.signal.aborted) return;
      setOptions({ eventos: data.eventos, generos: data.generos, carreras: data.carreras, anios: data.anios });
      setState({ query, attempt, rows: data.resumen });
    }).catch(error => {
      if (!abort.signal.aborted) setState({ query, attempt, error: errorMessage(error) });
    });
    return () => abort.abort();
  }, [preview, query, attempt]);

  function change(event) {
    setExportError('');
    const { name, value } = event.target;
    setFilters(previous => ({ ...previous, [name]: value }));
  }

  async function exportExcel() {
    setExporting(true);
    setExportError('');
    try {
      const response = await api.get(`${endpoint}/excel?${query}`, { responseType: 'blob' });
      download('inscripciones-incubadora.xlsx', response.data, response.data.type);
    } catch {
      setExportError('No se pudo exportar el Excel. Intenta de nuevo.');
    } finally {
      setExporting(false);
    }
  }

  if (preview) return <Panel title="Inscripciones a eventos de Incubadora">
    <p>Entra como coordinador para consultar inscripciones y exportar el reporte.</p>
  </Panel>;

  return <section className="form-stack">
    <Panel title="Inscripciones a eventos de Incubadora" className="form-stack">
      <p className="helper">Cada inscripción confirmada cuenta una vez en su evento. El mes corresponde a la fecha de inscripción. Los registros sin fecha aparecen al seleccionar Todos los meses.</p>
      <div className="form-grid">
        <Field label="Mes de inscripción" value={month} onChange={event => {
          setExportError('');
          setMonth(event.target.value);
        }}>
          <option value="">Todos los meses</option>
          {monthsOfYear.map(({ value, label }) => <option key={value} value={value}>{label}</option>)}
        </Field>
        <Field label="Año" value={year} disabled={!month} onChange={event => {
          setExportError('');
          setYear(event.target.value);
        }}>
          {years.map(value => <option key={value}>{value}</option>)}
        </Field>
        <Field label="Evento" name="evento" value={filters.evento} onChange={change}>
          <option value="">Todos los eventos</option>
          {options.eventos.map(event => <option key={event.id} value={event.id}>{event.nombre} · {dateLabel(event.fecha)}</option>)}
        </Field>
        <Field label="Género" name="genero" value={filters.genero} onChange={change}>
          <option value="">Todos los géneros</option>
          {options.generos.map(value => <option key={value}>{value}</option>)}
        </Field>
        <Field label="Carrera" name="carrera" value={filters.carrera} onChange={change}>
          <option value="">Todas las carreras</option>
          {options.carreras.map(value => <option key={value}>{value}</option>)}
        </Field>
      </div>
      <div className="row">
        <button type="button" className="button secondary" onClick={exportExcel} disabled={!current?.rows || exporting}>
          {exporting ? 'Exportando…' : 'Exportar Excel (.xlsx)'}
        </button>
      </div>
      {exportError && <p role="alert" className="error">{exportError}</p>}
    </Panel>
    {!current ? <Skeleton label="Cargando inscripciones…" />
      : current.error ? <Panel>
        <p role="alert" className="error">{current.error}</p>
        <button type="button" className="button secondary" onClick={() => setAttempt(value => value + 1)}>Reintentar</button>
      </Panel>
      : <ReportCharts rows={current.rows} month={selectedMonth} />}
  </section>;
}
