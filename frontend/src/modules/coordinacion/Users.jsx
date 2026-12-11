import { useState } from 'react';
import { errorMessage, usePortal } from '../../shared/portal/PortalContext.jsx';
import api from '../../shared/api/client.js';
import { roleNames, specialties, uid } from '../../shared/portal/data.js';
import { Form, Badge, Field, Heading, Modal, Panel, Table, formValues } from '../../shared/portal/ui.jsx';


export function Users() {
  const { data, user, preview, update, refresh, notify } = usePortal();
  const [recovering, setRecovering] = useState(null);
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState('');
  const [editing, setEditing] = useState(null);
  const [lifecycle, setLifecycle] = useState(null);
  const [error, setError] = useState('');
  const rows = data.users.filter(u => `${u.nombre} ${u.correo}`.toLowerCase().includes(search.toLowerCase()) && (!filter || u.rol === filter));
  async function save(e) {
    e.preventDefault(); const values = formValues(e);
    if (data.users.some(u => u.id !== editing.id && u.correo.toLowerCase() === values.correo.trim().toLowerCase())) { setError('Ya existe un usuario con ese correo.'); return; }
    if (editing.id === user?.id && values.rol !== 'admin') { setError('Conserva tu rol de coordinador para mantener el acceso.'); return; }
    if (values.rol !== 'estudiante' && data.projects.some(p => p.owner === editing.id)) { setError('Este usuario tiene proyectos asociados; conserva su rol de Emprendedor.'); return; }
    if (!await update('users', { ...values, correo: values.correo.trim(), id: editing.id || uid() })) return; setEditing(null); setError(''); notify('Cuenta guardada.');
  }
  return <>
    <Heading eyebrow="COORDINACIÓN / USUARIOS" title="Usuarios registrados"
      description="Las personas que forman parte de nuestra comunidad."
      action={<button className="button" onClick={() => { setEditing({}); setError(''); }}>+ Nuevo usuario</button>} />
    <Panel>
      <div className="filters">
        <Field label="Buscar usuario" value={search} onChange={e => setSearch(e.target.value)} placeholder="Nombre o correo…" />
        <Field label="Rol" value={filter} onChange={e => setFilter(e.target.value)}>
          <option value="">Todos los roles</option>
          {Object.entries(roleNames).map(([id, name]) => <option value={id} key={id}>{name}</option>)}
        </Field>
      </div>
      <Table headings={['Nombre', 'Correo', 'Rol', 'Especialidad', 'Estado', 'Acciones']} empty={!rows.length}>
        {rows.map(account => {
          const active = account.activo !== false;
          const canManage = !preview && account.id !== user?.id && (account.rol !== 'admin' || user?.gestiona_accesos);
          return <tr key={account.id}>
            <td><strong>{account.nombre}</strong></td>
            <td>{account.correo}</td>
            <td><Badge>{roleNames[account.rol]}</Badge></td>
            <td>{account.especialidad || '—'}</td>
            <td><Badge>{active ? 'Activa' : 'De baja'}</Badge></td>
            <td><div className="row">
              <button className="text-button" onClick={() => { setEditing(account); setError(''); }}>Editar</button>
              {canManage && <>
                {active && <button className="text-button" onClick={() => setRecovering(account)}>Generar código de recuperación</button>}
                <button className="text-button" onClick={() => setLifecycle({ account, action: active ? 'disable' : 'restore' })}>
                  {active ? 'Dar de baja' : 'Reactivar'}
                </button>
                <button className="text-button danger" onClick={() => setLifecycle({ account, action: 'delete' })}>Baja definitiva</button>
              </>}
            </div></td>
          </tr>;
        })}
      </Table>
    </Panel>
    {recovering && <RecoveryModal account={recovering} onClose={() => setRecovering(null)} />}
    {editing && <Modal title={editing.id ? 'Editar usuario' : 'Nuevo usuario'} onClose={() => setEditing(null)}><Form className="form-stack" onSubmit={save}><Field label="Nombre completo" name="nombre" required maxLength={160} defaultValue={editing.nombre} /><Field label="Correo" name="correo" type="email" required defaultValue={editing.correo} /><Field label={editing.id ? "Nueva contraseña (opcional)" : "Contraseña inicial"} name="password" type="password" required={!editing.id} minLength={8} autoComplete="new-password" /><Field label="Rol" name="rol" defaultValue={editing.rol || 'estudiante'}>{Object.entries(roleNames).map(([id, name]) => <option key={id} value={id}>{name}</option>)}</Field><Field label="Especialidad" name="especialidad" defaultValue={editing.especialidad || ''}><option value="">Sin especialidad</option>{[...new Set([...specialties, ...data.users.map(u => u.especialidad).filter(Boolean)])].map(s => <option key={s}>{s}</option>)}</Field>{error && <p className="error" role="alert">{error}</p>}<button className="button">Guardar usuario</button></Form></Modal>}
    {lifecycle && <AccountLifecycleModal {...lifecycle} onClose={() => setLifecycle(null)}
      onDone={async message => { setLifecycle(null); notify(message); await refresh(); }} />}
  </>;
}
const lifecycleCopy = {
  disable: { title: 'Dar de baja', done: 'Cuenta dada de baja.' },
  restore: { title: 'Reactivar cuenta', done: 'Cuenta reactivada.' },
  delete: { title: 'Baja definitiva', done: 'Cuenta eliminada definitivamente.' },
};

function AccountLifecycleModal({ account, action, onClose, onDone }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const copy = lifecycleCopy[action];
  const permanent = action === 'delete';

  async function submit(event) {
    const { correo } = formValues(event);
    setError('');
    setBusy(true);
    try {
      const path = `/admin/usuarios/${account.id}`;
      if (permanent) await api.post(`${path}/baja-definitiva`, { correo });
      else await api.patch(`${path}/estado`, { activo: action === 'restore' });
      await onDone(copy.done);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return <Modal title={copy.title} onClose={() => { if (!busy) onClose(); }}>
    <Form className="form-stack" onSubmit={submit} busy={busy}>
      <p><strong>{account.nombre}</strong> · {account.correo}</p>
      {permanent ? <>
        <p><strong>Esta acción es irreversible.</strong> Se borrarán la cuenta y sus proyectos,
          archivos, solicitudes, inscripciones, pagos, tutorías, respuestas y registros de Innovación en el portal.</p>
        <p>También se borrarán las tutorías de sus horarios y los archivos que subió a otros expedientes.
          En registros compartidos se retirarán sus atribuciones y las responsabilidades operativas pasarán
          a tu cuenta. El borrado no genera reembolsos.</p>
        <Field label="Escribe el correo de la cuenta para confirmar" name="correo" type="email" required maxLength={254} autoComplete="off" />
      </> : <p>{action === 'restore'
        ? 'La persona podrá iniciar sesión de nuevo.'
        : 'La persona perderá el acceso y se cerrarán sus sesiones. Su historial se conservará y podrás reactivar la cuenta.'}</p>}
      {error && <p className="error" role="alert">{error}</p>}
      <div className="form-actions">
        <button className="button secondary" type="button" onClick={onClose}>Cancelar</button>
        <button className="button" type="submit">{busy ? 'Procesando…' : permanent ? 'Eliminar cuenta e historial' : copy.title}</button>
      </div>
    </Form>
  </Modal>;
}

function RecoveryModal({ account, onClose }) {
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function generate(event) {
    event.preventDefault();
    setError('');
    setBusy(true);
    try {
      const { data } = await api.post(`/admin/usuarios/${account.id}/recuperacion`, {
        identidad_verificada: true,
      });
      setResult(data);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return <Modal title="Código de recuperación" onClose={() => { if (!busy) onClose(); }}>
    <p><strong>{account.nombre}</strong> · {account.correo}</p>
    {result ? <>
      <p role="status">Código <strong>{result.codigo}</strong>. Vence en {result.vigencia_minutos} minutos y se usa una sola vez.</p>
      <p>Entrégalo a la persona verificada por un canal autorizado. El código solo se muestra aquí.</p>
      <button className="button" type="button" onClick={onClose}>Cerrar</button>
    </> : <Form className="form-stack" onSubmit={generate} busy={busy}>
      <label><input type="checkbox" required /> Confirmo que verifiqué la identidad de la persona según el procedimiento del Instituto.</label>
      {error && <p className="error" role="alert">{error}</p>}
      <button className="button" type="submit" disabled={busy}>{busy ? 'Generando…' : 'Generar código'}</button>
    </Form>}
  </Modal>;
}

export function Roles() {
  const { data } = usePortal();
  return <><Heading eyebrow="COORDINACIÓN / ROLES" title="Roles y permisos" description="Permisos aplicados por el servidor a cada cuenta." /><Panel><Table headings={['Rol', 'Descripción', 'Permisos generales']}>{data.roles.map(r => <tr key={r.id}><td><strong>{r.nombre}</strong></td><td>{r.descripcion}</td><td>{r.permisos}</td></tr>)}</Table><p className="helper">Asigna estos roles desde Usuarios. El catálogo define los accesos disponibles en la aplicación.</p></Panel></>;
}
