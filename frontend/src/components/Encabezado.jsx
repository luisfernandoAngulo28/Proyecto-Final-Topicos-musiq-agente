import { Link, useLocation } from 'react-router-dom'

import { useSesion } from '../sesion/SesionContext.jsx'
import { useTema } from '../tema/useTema.js'
import { IconoLuna, IconoSol, Logo } from './Iconos.jsx'

const MENU = [
  { ruta: '/', texto: 'Buscar', activaEn: ['/', '/resultado', '/analizar'] },
  { ruta: '/agente', texto: 'Agente', activaEn: ['/agente'] },
  { ruta: '/archivo', texto: 'Archivo', activaEn: ['/archivo'] },
  { ruta: '/historial', texto: 'Historial', activaEn: ['/historial'] },
  { ruta: '/metricas', texto: 'Métricas', activaEn: ['/metricas'] },
]

function iniciales(nombre) {
  const partes = nombre.split(' ').filter((parte) => parte.length > 2)
  return (partes.length ? partes : [nombre])
    .slice(0, 2)
    .map((parte) => parte[0].toUpperCase())
    .join('')
}

export default function Encabezado() {
  const { pathname } = useLocation()
  const { usuario, salir } = useSesion()
  const { tema, cambiarTema } = useTema()
  const etiquetaTema = tema === 'claro' ? 'Cambiar a modo oscuro' : 'Cambiar a modo claro'

  return (
    <header className="encabezado">
      <Link to="/" className="marca">
        <Logo />
        Musiq
      </Link>

      <nav className="menu" aria-label="Principal">
        {MENU.map(({ ruta, texto, activaEn }) => (
          <Link
            key={ruta}
            to={ruta}
            aria-current={activaEn.includes(pathname) ? 'page' : undefined}
          >
            {texto}
          </Link>
        ))}
      </nav>

      <div className="cuenta">
        <button
          type="button"
          className="boton-tema"
          onClick={cambiarTema}
          aria-label={etiquetaTema}
          title={etiquetaTema}
        >
          {tema === 'claro' ? <IconoLuna tamano={20} /> : <IconoSol tamano={20} />}
        </button>
        {usuario ? (
          <>
            <span className="avatar" aria-hidden="true">
              {iniciales(usuario.nombre)}
            </span>
            <span className="cuenta-nombre" title={usuario.nombre}>
              {usuario.nombre}
            </span>
            <button type="button" className="enlace" onClick={salir}>
              Salir
            </button>
          </>
        ) : (
          <Link to="/ingreso" className="boton boton-chico">
            Ingresar
          </Link>
        )}
      </div>
    </header>
  )
}
