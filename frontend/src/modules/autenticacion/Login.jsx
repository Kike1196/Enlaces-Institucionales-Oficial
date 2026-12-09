import { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { jwtDecode } from 'jwt-decode';
import BrandImage from '../../shared/BrandImage.jsx';
import api from '../../shared/api/client.js';
import { Field, Form } from '../../shared/portal/ui.jsx';
import { errorMessage } from '../../shared/portal/PortalContext.jsx';

const titles = {
  login: 'Bienvenido de vuelta',
  code: 'Verifica tu inicio de sesión',
  recovery: 'Recupera tu contraseña',
  reset: 'Crea una nueva contraseña',
  change: 'Cambia tu contraseña',
};

export default function Login({ change = false }) {
  const [step, setStep] = useState(change ? 'change' : 'login');
  const [correo, setCorreo] = useState('');
  const [error, setError] = useState('');
  const { state } = useLocation();
  const [notice, setNotice] = useState(state?.passwordChanged ? 'Tu contraseña se actualizó. Inicia sesión nuevamente.' : '');
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();
  const resetting = step === 'reset';
  const recovering = step === 'recovery' || resetting;
  const newPassword = resetting || step === 'change';

  function show(next) {
    setError('');
    setNotice('');
    setStep(next);
  }

  async function submit(event) {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(event.currentTarget));
    setError('');
    if (newPassword && values.password !== values.confirmacion) {
      setError('Las contraseñas no coinciden.');
      return;
    }
    setBusy(true);
    try {
      if (newPassword) {
        if (step === 'change') {
          await api.post('/auth/password', {
            password_actual: values.password_actual, password: values.password,
          });
        } else {
          await api.post('/auth/recuperacion/confirmar', {
            correo, codigo: values.codigo, password: values.password,
          });
        }
        localStorage.removeItem('access_token');
        localStorage.removeItem('rol');
        show('login');
        setNotice('Tu contraseña se actualizó. Inicia sesión nuevamente.');
        if (change) navigate('/login', { replace: true, state: { passwordChanged: true } });
        return;
      }
      const { data } = step === 'code'
        ? await api.post('/auth/login/codigo', { correo, codigo: values.codigo })
        : await api.post('/auth/login', { correo, password: values.password_actual });
      if (data.codigo_requerido) {
        show('code');
        setNotice('Escribe el código enviado al correo registrado en tu cuenta.');
        return;
      }
      const { rol } = jwtDecode(data.access_token);
      localStorage.setItem('access_token', data.access_token);
      localStorage.setItem('rol', rol);
      const portal = { admin: 'coordinador', estudiante: 'emprendedor', externo: 'externo' };
      navigate('/' + portal[rol] + '/inicio');
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth-page min-h-screen bg-appbg flex items-center justify-center px-4 font-body">
      <div className="auth-shell">
        <div className="auth-identity">
          <BrandImage priority sizes="(min-width: 768px) 25vw, 46vw" />
          <p className="brand-motto">Conectando ideas, generando oportunidades</p>
          {change ? <button type="button" className="auth-home" onClick={() => navigate(-1)}>Volver</button>
            : <Link className="auth-home" to="/">Volver al inicio</Link>}
        </div>
        <section className="auth-card">
          <h1 className={`font-display text-2xl text-guinda-dark mb-6${recovering ? ' text-center' : ''}`}>{titles[step]}</h1>
          {notice && <p role="status">{notice}</p>}
          {step === 'recovery' ? <div className="auth-recovery-actions">
            <p>Solicita un código a Coordinación e indica el correo registrado en tu cuenta. Coordinación verificará tu identidad antes de entregarte el código.</p>
            <Link className="button" to="/contacto">Consultar el contacto de Coordinación</Link>
            <button className="button" type="button" onClick={() => show('reset')}>Ya tengo un código de Coordinación</button>
          </div> : <Form key={step} onSubmit={submit} busy={busy} className="form-stack">
            {(step === 'login' || resetting) && (
              <Field label="Correo de tu cuenta" id="correo" name="correo" type="email" maxLength={254}
                autoComplete="username" required value={correo} onChange={e => setCorreo(e.target.value)} />
            )}
            {(step === 'login' || step === 'change') && (
              <Field label={change ? 'Contraseña actual' : 'Contraseña'} id="password" name="password_actual"
                type="password" maxLength={72} autoComplete="current-password" required />
            )}
            {(step === 'code' || resetting) && (
              <Field label="Código de 8 dígitos" name="codigo" inputMode="numeric"
                autoComplete="one-time-code" pattern="[0-9]{8}" maxLength={8} required autoFocus />
            )}
            {newPassword && <>
              <Field label="Nueva contraseña" name="password" type="password" minLength={8}
                maxLength={72} autoComplete="new-password" required />
              <Field label="Confirma la nueva contraseña" name="confirmacion" type="password"
                minLength={8} maxLength={72} autoComplete="new-password" required />
            </>}
            {error && <p className="text-sm text-red-600" role="alert">{error}</p>}
            <button type="submit" className={resetting ? 'button auth-recovery-submit' : 'button'} disabled={busy}>
              {busy ? 'Procesando…' : ({
                login: 'Iniciar sesión', code: 'Verificar código',
                reset: 'Restablecer contraseña', change: 'Guardar contraseña',
              })[step]}
            </button>
          </Form>}
          {!change && <div className="auth-recovery-actions mt-6">
            {step === 'login' ? <>
              <button className="button" type="button" disabled={busy} onClick={() => show('recovery')}>
                ¿Olvidaste tu contraseña?
              </button>
              <Link to="/registro">Crear cuenta</Link>
            </> : <>
              <button className="text-button" type="button" disabled={busy} onClick={() => show('login')}>
                Volver a iniciar sesión
              </button>
              {resetting && <button className="button" type="button" disabled={busy}
                onClick={() => show('recovery')}>Volver a recuperación</button>}
            </>}
          </div>}
        </section>
      </div>
    </div>
  );
}
