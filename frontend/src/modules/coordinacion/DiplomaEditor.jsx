import { useEffect, useRef, useState } from 'react';
import { Field } from '../../shared/portal/ui.jsx';
import './diploma-editor.css';

const names = {
  texto: 'Texto libre',
  estudiante: 'Nombre del estudiante',
  evento: 'Nombre del evento',
  fecha: 'Fecha de registro',
  logo: 'Logo PNG',
};
const samples = {
  estudiante: 'María Fernanda Hernández',
  evento: 'Nombre del evento',
  fecha: '15/01/2027',
};
const text = (tipo, y, tamano, texto = '') => ({ tipo, x: 10, y, ancho: 80, tamano, texto });

export function initialDiplomaDesign() {
  return {
    activo: false,
    orientacion: 'horizontal',
    elementos: [
      text('texto', 22, 38, 'Diploma de inscripción'),
      text('estudiante', 43, 32),
      text('evento', 55, 23),
      text('fecha', 68, 17),
    ],
  };
}

const clamp = (value, max) => Math.min(max, Math.max(0, value));
const round = value => Math.round(value * 10) / 10;
const readImage = source => new Promise((resolve, reject) => {
  const image = new Image();
  image.onload = () => resolve(image);
  image.onerror = reject;
  image.src = source;
});
const readFile = file => new Promise((resolve, reject) => {
  const reader = new FileReader();
  reader.onload = () => resolve(reader.result);
  reader.onerror = reject;
  reader.readAsDataURL(file);
});

export function DiplomaEditor({ design, onChange, eventName, onReadingLogos }) {
  const canvas = useRef(null);
  const drag = useRef(null);
  const bounds = useRef([]);
  const adding = useRef(false);
  const [selected, setSelected] = useState(null);
  const [newKind, setNewKind] = useState('texto');
  const [error, setError] = useState('');
  const item = design.elementos[selected];
  const wide = design.orientacion === 'horizontal';
  const [width, height] = wide ? [842, 595] : [595, 842];

  useEffect(() => {
    const context = canvas.current.getContext('2d');
    let cancelled = false;
    Promise.all(design.elementos.map(element => element.tipo === 'logo'
      ? readImage(element.png).catch(() => null) : null)).then(images => {
      if (cancelled) return;
      context.clearRect(0, 0, width, height);
      context.fillStyle = 'white';
      context.fillRect(0, 0, width, height);
      bounds.current = design.elementos.map((element, index) => {
        const left = width * element.x / 100;
        const top = height * element.y / 100;
        const boxWidth = width * element.ancho / 100;
        const image = images[index];
        if (image) {
          const scale = Math.min(boxWidth / image.width, (height - top) / image.height);
          const imageWidth = image.width * scale;
          const imageHeight = image.height * scale;
          context.drawImage(image, left, top, imageWidth, imageHeight);
          return { left, top, width: imageWidth, height: imageHeight };
        }
        if (element.tipo === 'logo') return { left, top, width: boxWidth, height: 20 };
        const value = (element.tipo === 'texto' ? element.texto
          : element.tipo === 'evento' ? eventName || samples.evento : samples[element.tipo]).trim().replace(/\s+/g, ' ');
        let size = Math.min(element.tamano, height - top);
        context.font = `${size}px Helvetica, Arial, sans-serif`;
        const measured = context.measureText(value).width;
        if (measured > boxWidth) size *= boxWidth / measured;
        context.font = `${size}px Helvetica, Arial, sans-serif`;
        context.textAlign = 'center';
        context.fillStyle = 'black';
        context.fillText(value, left + boxWidth / 2, top + size * 0.8);
        return { left, top, width: boxWidth, height: Math.max(size, 12) };
      });
      const box = bounds.current[selected];
      if (box) {
        context.strokeStyle = '#315fa5';
        context.lineWidth = 2;
        context.setLineDash([5, 3]);
        context.strokeRect(box.left, box.top, box.width, box.height);
        context.setLineDash([]);
      }
    });
    return () => { cancelled = true; };
  }, [design.elementos, eventName, width, height, selected]);

  function replace(index, changes) {
    onChange(current => ({ ...current, elementos: current.elementos.map((element, i) => i === index ? { ...element, ...changes } : element) }));
  }

  function add(element) {
    onChange(current => ({ ...current, elementos: [...current.elementos, element] }));
    setSelected(design.elementos.length);
  }

  async function addLogos(files, point = { x: 8, y: 8 }) {
    if (adding.current) return;
    adding.current = true;
    onReadingLogos(true);
    setError('');
    const images = [];
    try {
      const count = design.elementos.filter(element => element.tipo === 'logo').length;
      if (!files.length) return;
      if (count + files.length > 4 || design.elementos.length + files.length > 20) {
        throw new Error('Puedes añadir hasta cuatro logos y veinte elementos en total.');
      }
      for (const file of files) {
        if (file.size > 512 * 1024) throw new Error('Cada PNG puede pesar hasta 512 KB.');
        const png = await readFile(file);
        if (!png.startsWith('data:image/png;base64,')) throw new Error('Selecciona archivos PNG.');
        const image = await readImage(png);
        if (Math.max(image.width, image.height) > 2048) throw new Error('Cada lado del PNG puede medir hasta 2048 píxeles.');
        images.push({ tipo: 'logo', x: round(clamp(point.x + images.length * 3, 82)), y: round(clamp(point.y, 95)), ancho: 18, png });
      }
      onChange(current => {
        const available = Math.min(20 - current.elementos.length, 4 - current.elementos.filter(element => element.tipo === 'logo').length);
        return { ...current, elementos: [...current.elementos, ...images.slice(0, available)] };
      });
    } catch (failure) {
      setError(failure.message || 'No se pudo leer el archivo PNG.');
    } finally {
      adding.current = false;
      onReadingLogos(false);
    }
  }

  function position(event) {
    const box = canvas.current.getBoundingClientRect();
    return {
      x: (event.clientX - box.left) / box.width * 100,
      y: (event.clientY - box.top) / box.height * 100,
    };
  }

  function startDrag(event) {
    if (!event.isPrimary || event.button !== 0) return;
    const point = position(event);
    const x = point.x * width / 100;
    const y = point.y * height / 100;
    const index = bounds.current.findLastIndex(box => x >= box.left && x <= box.left + box.width && y >= box.top && y <= box.top + box.height);
    setSelected(index >= 0 ? index : null);
    if (index < 0) return;
    const element = design.elementos[index];
    if (!element) return;
    drag.current = { index, dx: point.x - element.x, dy: point.y - element.y };
    event.currentTarget.setPointerCapture(event.pointerId);
  }

  function moveDrag(event) {
    if (!event.isPrimary || !drag.current) return;
    const { index, dx, dy } = drag.current;
    const point = position(event);
    replace(index, {
      x: round(clamp(point.x - dx, 100 - design.elementos[index].ancho)),
      y: round(clamp(point.y - dy, 95)),
    });
  }

  return <section className="form-stack">
    <Field label="Orientación de la hoja" value={design.orientacion} onChange={event => onChange({ ...design, orientacion: event.target.value })}>
      <option value="horizontal">Horizontal (apaisada)</option>
      <option value="vertical">Vertical (retrato)</option>
    </Field>
    <p className="helper">Arrastra los logos PNG a la hoja. Puedes mover los elementos en el lienzo o ajustar su posición en los campos X e Y.</p>
    <canvas
      ref={canvas}
      className="diploma-sheet"
      width={width}
      height={height}
      aria-label="Vista previa del diploma"
      onDragOver={event => event.preventDefault()}
      onDrop={event => {
        event.preventDefault();
        addLogos([...event.dataTransfer.files], position(event));
      }}
      onPointerDown={startDrag}
      onPointerMove={moveDrag}
      onLostPointerCapture={() => { drag.current = null; }}
    />
    <div className="form-grid">
      <Field label="Cargar logos PNG" type="file" accept="image/png" multiple onChange={event => {
        addLogos([...event.target.files]);
        event.target.value = '';
      }} />
      <Field label="Campo para agregar" value={newKind} onChange={event => setNewKind(event.target.value)}>
        {Object.entries(names).filter(([kind]) => kind !== 'logo').map(([kind, name]) => <option key={kind} value={kind}>{name}</option>)}
      </Field>
    </div>
    <div className="row">
      <button type="button" className="button secondary" disabled={design.elementos.length >= 20}
        onClick={() => add(text(newKind, 10, 22, newKind === 'texto' ? 'Nuevo texto' : ''))}>Agregar campo</button>
    </div>
    {error && <p className="error" role="alert">{error}</p>}
    {design.elementos.length > 0 && <Field label="Elemento para editar" value={selected ?? ''} onChange={event => setSelected(event.target.value === '' ? null : Number(event.target.value))}>
      <option value="">Selecciona un elemento</option>
      {design.elementos.map((element, index) => <option key={index} value={index}>{index + 1}. {element.tipo === 'texto' ? element.texto || names.texto : names[element.tipo]}</option>)}
    </Field>}
    {item && <>
      {item.tipo === 'texto' && <Field label="Texto del diploma" value={item.texto} maxLength={160}
        onChange={event => replace(selected, { texto: event.target.value })} />}
      <div className="form-grid">
        <Field label="X · Posición horizontal (%)" type="number" min="0" max={round(100 - item.ancho)} step="0.1" value={item.x}
          onChange={event => replace(selected, { x: round(clamp(Number(event.target.value), 100 - item.ancho)) })} />
        <Field label="Y · Posición vertical (%)" type="number" min="0" max="95" step="0.1" value={item.y}
          onChange={event => replace(selected, { y: round(clamp(Number(event.target.value), 95)) })} />
        <Field label="Ancho (%)" type="number" min="5" max={round(100 - item.x)} step="0.1" value={item.ancho}
          onChange={event => replace(selected, { ancho: round(Math.max(5, clamp(Number(event.target.value), 100 - item.x))) })} />
        {item.tipo !== 'logo' && <Field label="Tamaño del texto (pt)" type="number" min="8" max="64" step="1" value={item.tamano}
          onChange={event => replace(selected, { tamano: Math.max(8, clamp(Number(event.target.value), 64)) })} />}
      </div>
      <div className="row"><button type="button" className="text-button danger" onClick={() => {
        onChange({ ...design, elementos: design.elementos.filter((_, index) => index !== selected) });
        setSelected(null);
      }}>Quitar elemento</button></div>
    </>}
  </section>;
}
