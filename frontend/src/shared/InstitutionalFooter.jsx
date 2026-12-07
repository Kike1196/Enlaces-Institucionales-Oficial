import { Link } from 'react-router-dom';
import BrandImage from './BrandImage.jsx';
import { useRemote } from '../modules/innovatec/api.js';

const DEFAULT_CONTACT = {
  correos: [
    'maria.ro@saltillo.tecnm.mx',
    'rosario.er@saltillo.tecnm.mx',
    'incubadora.its@itsaltillo.edu.mx',
  ],
  telefono: '844 288 9460 ext. 1010',
  horario: 'Consultar directamente con el Departamento de Gestión Tecnológica y Vinculación.',
};

export default function InstitutionalFooter({ navigation = true }) {
  const config = useRemote('/public/enlaces/configuracion');
  const contacts = config.data?.contactos || {};

  const correos = contacts.correo
  ? [contacts.correo]
  : DEFAULT_CONTACT.correos;
  const telefono = contacts.telefono || DEFAULT_CONTACT.telefono;
  const horario = contacts.horario || DEFAULT_CONTACT.horario;

  return (
    <footer className="enlaces-footer" id="contacto">
      <div className="enlaces-footer-inner">
        <div>
          <BrandImage maxWidth={180} sizes="180px" />
          <p className="brand-motto">
            Conectando ideas, generando oportunidades
          </p>
        </div>

        {navigation && (
          <nav aria-label="Secciones institucionales">
            <h2>Enlaces Institucionales ITS</h2>
            <Link to="/">Inicio</Link>
            <Link to="/incubadora">Incubadora de Empresas</Link>
            <Link to="/innovatec">InnovaTec</Link>
            <Link to="/vinculacion">Vinculación</Link>
            <Link to="/eventos">Eventos</Link>
            <Link to="/contacto">Contacto</Link>
          </nav>
        )}

        <div className="institutional-footer-contact">
          <h2>Contacto institucional</h2>
          <p>Instituto Tecnológico de Saltillo</p>
          <p>Departamento de Gestión Tecnológica y Vinculación</p>

          {config.error && <p role="alert">{config.error}</p>}

        <div className="institutional-email-list">
          <strong>Correos institucionales:</strong>
          <ul>
            {correos.map(email => (
              <li key={email}>
                <a href={`mailto:${email}`}>{email}</a>
              </li>
            ))}
          </ul>
        </div>

          <p>
            <strong>Teléfono:</strong>{' '}
            <a href="tel:+528442889460">{telefono}</a>
          </p>

          <p>
            <strong>Horario:</strong> {horario}
          </p>

          <p>
            <strong>Dirección:</strong>
            <br />
            Blvd. Venustiano Carranza #2400,
            Col. Tecnológico,
            C.P. 25280,
            Saltillo, Coahuila, México.
          </p>

          <Link to="/aviso-de-privacidad">
            Aviso de privacidad
          </Link>

          <h2>Redes institucionales</h2>
          <ul className="social-placeholders">
            {['Instagram', 'TikTok', 'WhatsApp', 'Facebook'].map(network => (
              <li key={network}>
                {contacts[network.toLowerCase()] ? (
                  <a
                    href={contacts[network.toLowerCase()]}
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    {network}
                  </a>
                ) : (
                  <span>{network}: Próximamente</span>
                )}
              </li>
            ))}
          </ul>
        </div>
      </div>

      <div className="enlaces-footer-bottom">
        Enlaces Institucionales ITS · Tecnológico Nacional de México ·
        Instituto Tecnológico de Saltillo
      </div>
    </footer>
  );
}
