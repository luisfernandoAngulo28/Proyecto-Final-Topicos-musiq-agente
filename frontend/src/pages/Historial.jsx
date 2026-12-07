import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import { responderEraEsta, verHistorial } from '../api/cliente.js'
import { estadoDesdeHistorial, porcentaje } from '../busqueda.js'
import Caratula from '../components/Caratula.jsx'
import {
  IconoArchivo,
  IconoCheck,
  IconoEquis,
  IconoMicrofono,
  IconoTexto,
} from '../components/Iconos.jsx'
import { useSesion } from '../sesion/SesionContext.jsx'

const LIMITE = 10

const FILTROS = [
  { id: 'todas', etiqueta: 'Todas' },
  { id: 'texto', etiqueta: 'Texto' },
  { id: 'voz', etiqueta: 'Voz' },
  { id: 'archivo', etiqueta: 'Archivo' },
  { id: 'acerto', etiqueta: 'Acertó' },
  { id: 'no_era', etiqueta: 'No era' },
  { id: 'sin_responder', etiqueta: 'Sin responder' },
]

const ETIQUETA_ORIGEN = { texto: 'Texto', voz: 'Voz', archivo: 'Archivo' }

function IconoDeOrigen({ origen }) {
  if (origen === 'voz') return <IconoMicrofono />
  if (origen === 'archivo') return <IconoArchivo />
  return <IconoTexto />
}

function formatearFecha(iso) {
  if (!iso) return ''
  const fecha = new Date(iso)
  if (Number.isNaN(fecha.getTime())) return ''
  return fecha.toLocaleString('es-ES', {
    day: '2-digit',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export default function Historial() {
  const { usuario } = useSesion()
  const [filtro, setFiltro] = useState('todas')
  const [desde, setDesde] = useState(0)
  const [datos, setDatos] = useState(null)
  const [cargando, setCargando] = useState(false)
  const [error, setError] = useState('')
  const [respondiendoId, setRespondiendoId] = useState(null)

  useEffect(() => {
    if (!usuario) return undefined
    let vigente = true
    setCargando(true)
    setError('')
    verHistorial({ filtro, limite: LIMITE, desde })
      .then((respuesta) => {
        if (vigente) setDatos(respuesta)
      })
      .catch((e) => {
        if (vigente) setError(e.message)
      })
      .finally(() => {
        if (vigente) setCargando(false)
      })
    return () => {
      vigente = false
    }
  }, [usuario, filtro, desde])

  if (!usuario) {
    return (
      <section className="tarjeta pila">
        <span className="ceja">Historial personal</span>
        <h1 className="titulo">Tu historial</h1>
        <p className="parrafo suave">
          Ingresa con tu cuenta para ver las canciones que buscaste, filtrarlas por origen y
          responder «¿Era esta?».
        </p>
        <div className="hilera">
          <Link to="/ingreso" state={{ volverA: '/historial' }} className="boton-principal">
            Ingresar o crear cuenta
          </Link>
          <Link to="/" className="boton">
            Buscar una canción
          </Link>
        </div>
      </section>
    )
  }

  function elegirFiltro(nuevoFiltro) {
    setFiltro(nuevoFiltro)
    setDesde(0)
  }

  async function cambiarRespuesta(busquedaId, eraEsta) {
    setRespondiendoId(busquedaId)
    setError('')
    try {
      await responderEraEsta(busquedaId, eraEsta)
      const actualizado = await verHistorial({ filtro, limite: LIMITE, desde })
      setDatos(actualizado)
    } catch (e) {
      setError(e.message)
    } finally {
      setRespondiendoId(null)
    }
  }

  const resumen = datos?.resumen ?? { total: 0, con_respuesta: 0, acertadas: 0 }
  const busquedas = datos?.busquedas ?? []
  const totalFiltrado = datos?.total_filtrado ?? 0
  const hayAnterior = desde > 0
  const haySiguiente = desde + LIMITE < totalFiltrado

  return (
    <div className="pila-grande">
      <header className="pila-chica">
        <span className="ceja">Cuenta de {usuario.nombre}</span>
        <h1 className="titulo">Tu historial</h1>
        <p className="entrada">
          {resumen.total} {resumen.total === 1 ? 'búsqueda' : 'búsquedas'} · {resumen.con_respuesta}{' '}
          con respuesta · {resumen.acertadas} acertó
        </p>
      </header>

      <div className="filtros" role="group" aria-label="Filtrar búsquedas">
        {FILTROS.map((f) => (
          <button
            key={f.id}
            type="button"
            className={`chip ${filtro === f.id ? 'chip-activo' : ''}`}
            aria-pressed={filtro === f.id}
            onClick={() => elegirFiltro(f.id)}
          >
            {f.etiqueta}
          </button>
        ))}
      </div>

      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}

      {cargando && !datos && <p className="parrafo suave">Cargando tu historial…</p>}

      {!cargando && busquedas.length === 0 && (
        <section className="tarjeta pila">
          <h2 className="subtitulo">
            {filtro === 'todas'
              ? 'Todavía no tienes búsquedas guardadas'
              : 'No hay búsquedas con este filtro'}
          </h2>
          <p className="parrafo suave">
            {filtro === 'todas'
              ? 'Escribe, canta o sube un archivo de fragmentos y tus resultados quedarán aquí.'
              : 'Prueba cambiando el filtro o busca una nueva canción.'}
          </p>
          <div>
            <Link to="/" className="boton-principal">
              Buscar una canción
            </Link>
          </div>
        </section>
      )}

      {busquedas.length > 0 && (
        <div className="pila">
          {busquedas.map((fila) => (
            <article key={fila.id} className="tarjeta tarjeta-chica pila">
              <div className="hilera-separada">
                <span className="hilera">
                  <span className="pill pill-neutra">
                    <IconoDeOrigen origen={fila.origen} />
                    {ETIQUETA_ORIGEN[fila.origen] ?? fila.origen}
                  </span>
                  <span className="nota">{formatearFecha(fila.creado_en)}</span>
                </span>
                <span className="hilera">
                  {fila.respuesta === true && <span className="pill pill-ok">Acertó</span>}
                  {fila.respuesta === false && <span className="pill pill-aviso">No era</span>}
                  {fila.respuesta === null && (
                    <span className="pill pill-neutra">Sin responder</span>
                  )}
                </span>
              </div>

              <div className="hilera-separada">
                <div className="hilera-cancion">
                  <Caratula titulo={fila.titulo} artista={fila.artista} tamano="mini" />
                  <div className="pila-chica">
                    <Link
                      to="/resultado"
                      state={estadoDesdeHistorial(fila, usuario)}
                      className="subtitulo enlace-cancion"
                    >
                      {fila.titulo} · <span className="suave">{fila.artista}</span>
                    </Link>
                    <div className="buscaste suave">«{fila.fragmento}»</div>
                  </div>
                </div>
                <span className="pill pill-neutra">
                  {porcentaje(fila.probabilidad)} · {fila.modelo}
                </span>
              </div>

              <div className="hilera-separada linea-acciones">
                <Link
                  to="/resultado"
                  state={estadoDesdeHistorial(fila, usuario)}
                  className="enlace"
                >
                  Ver detalle →
                </Link>
                <div className="hilera">
                  <span className="nota">¿Era esta?</span>
                  <button
                    type="button"
                    className={`boton boton-chico ${fila.respuesta === true ? 'chip-activo' : ''}`}
                    disabled={respondiendoId === fila.id}
                    onClick={() => cambiarRespuesta(fila.id, true)}
                  >
                    <IconoCheck tamano={16} />
                    Sí
                  </button>
                  <button
                    type="button"
                    className={`boton boton-chico ${fila.respuesta === false ? 'chip-activo' : ''}`}
                    disabled={respondiendoId === fila.id}
                    onClick={() => cambiarRespuesta(fila.id, false)}
                  >
                    <IconoEquis tamano={16} />
                    No
                  </button>
                </div>
              </div>
            </article>
          ))}
        </div>
      )}

      {(hayAnterior || haySiguiente) && (
        <nav className="hilera-separada" aria-label="Paginación del historial">
          <button
            type="button"
            className="boton boton-chico"
            disabled={!hayAnterior || cargando}
            onClick={() => setDesde(Math.max(0, desde - LIMITE))}
          >
            ← Anteriores
          </button>
          <span className="nota">
            Mostrando {desde + 1}–{Math.min(desde + busquedas.length, totalFiltrado)} de{' '}
            {totalFiltrado}
          </span>
          <button
            type="button"
            className="boton boton-chico"
            disabled={!haySiguiente || cargando}
            onClick={() => setDesde(desde + LIMITE)}
          >
            Siguientes →
          </button>
        </nav>
      )}
    </div>
  )
}
