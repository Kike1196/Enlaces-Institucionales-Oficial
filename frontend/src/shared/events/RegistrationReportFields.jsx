import { usePortal } from '../portal/PortalContext.jsx';
import { Field } from '../portal/ui.jsx';

export function RegistrationReportFields() {
  const { user } = usePortal();
  return <fieldset className="form-stack">
    <legend>Datos opcionales para el reporte de Incubadora</legend>
    <Field label="Carrera" name="carrera" maxLength={160} defaultValue={user?.especialidad || ''} />
    <Field label="Género" name="genero" defaultValue="">
      <option value="">Seleccionar</option>
      {['Femenino', 'Masculino', 'No binario', 'Otro', 'Prefiero no decirlo'].map(value => <option key={value}>{value}</option>)}
    </Field>
    <Field label="Número de control (si aplica)" name="numero_control" maxLength={30} />
  </fieldset>;
}

export function registrationReportData(form) {
  const values = new FormData(form);
  return {
    carrera: values.get('carrera')?.trim() || '',
    genero: values.get('genero') || null,
    numero_control: values.get('numero_control')?.trim() || '',
  };
}
