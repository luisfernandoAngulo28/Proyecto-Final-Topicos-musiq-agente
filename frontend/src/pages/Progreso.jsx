import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import { EVENTO_PROGRESO, verClasificacion } from '../api/cliente.js'
import { IconoCheck, IconoFuego, IconoRayo, IconoTrofeo } from '../components/Iconos.jsx'
import { useProgreso } from '../juego/useProgreso.js'
import { useSesion } from '../sesion/SesionContext.jsx'

const ENLACE_MISION = { identificar: '/', responder: '/historial', reto: '/reto' }

function Misiones({ misiones }) {
  return (
    <section className="tarjeta pila" aria-labelledby="misiones">
      <div className="hilera-separada">
        <h2 id="misiones" className="subtitulo">
          Misiones de hoy
        </h2>
        <span className="pill pill-neutra">
          {misiones.filter((m) => m.completa).length} de {misiones.length}
        </span>
      </div>
      <ul className="misiones">
        {misiones.map((mision) => (
          <li key={mision.id} className={`mision ${mision.completa ? 'mision-completa' : ''}`}>
            <span className="mision-icono">
              {mision.completa ? <IconoCheck tamano={20} /> : <IconoRayo tamano={20} />}
            </span>
            <div className="mision-datos">
              <div className="hilera-separada">
                <Link to={ENLACE_MISION[mision.id]} className="mision-titulo">
                  {mision.titulo}
                </Link>
                <span className="nota">
                  {mision.actual} / {mision.meta}
                </span>
              </div>
              <span className="barra">
                <span style={{ width: `${(mision.actual / mision.meta) * 100}%` }} />
              </span>
            </div>
          </li>
        ))}
      </ul>
      <p className="nota">Las misiones se reinician cada día a medianoche (hora de Bolivia).</p>
    </section>
  )
}

function Clasificacion() {
  const { usuario } = useSesion()
  const [datos, setDatos] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let vigente = true
    const cargar = () =>
      verClasificacion()
        .then((d) => vigente && setDatos(d))
        .catch((e) => vigente && setError(e.message))
    cargar()
    window.addEventListener(EVENTO_PROGRESO, cargar)
    return () => {
      vigente = false
      window.removeEventListener(EVENTO_PROGRESO, cargar)
    }
  }, [usuario])

  return (
    <section className="tarjeta pila" aria-labelledby="clasificacion">
      <div className="hilera-separada">
        <h2 id="clasificacion" className="subtitulo">
          Clasificación
        </h2>
        {datos?.mi_posicion && <span className="pill pill-ok">Vas #{datos.mi_posicion}</span>}
      </div>
      {error && <p className="error">{error}</p>}
      {!datos && !error && (
        <div className="pila-chica" aria-busy="true">
          {[0, 1, 2].map((i) => (
            <div key={i} className="esqueleto esqueleto-fila" />
          ))}
        </div>
      )}
      {datos?.usuarios.length === 0 && (
        <p className="suave">Todavía nadie suma XP. ¡Busca una canción o juega un reto!</p>
      )}
      {datos?.usuarios.length > 0 && (
        <ol className="ranking">
          {datos.usuarios.map((fila) => (
            <li key={fila.posicion} className={`ranking-fila ${fila.soy_yo ? 'ranking-yo' : ''}`}>
              <span className={`ranking-posicion ranking-${fila.posicion}`}>{fila.posicion}</span>
              <span className="ranking-nombre">
                {fila.nombre}
                {fila.soy_yo && <span className="nota"> (tú)</span>}
              </span>
              <span className="ranking-xp">{fila.xp} XP</span>
            </li>
          ))}
        </ol>
      )}
      <p className="nota">Solo se muestra el nombre y la inicial del apellido.</p>
    </section>
  )
}

export default function Progreso() {
  const { usuario } = useSesion()
  const progreso = useProgreso()

  return (
    <div className="pila-grande">
      <header className="pila-chica">
        <span className="ceja">Tu progreso</span>
        <h1 className="titulo">Sigue sumando XP</h1>
        <p className="entrada">
          Ganas 10 XP por cada canción que identificas, 5 por responder «¿Era esta?» y 10 por cada
          acierto en el reto.
        </p>
      </header>

      {!usuario && (
        <section className="tarjeta pila">
          <h2 className="subtitulo">Ingresa para guardar tu progreso</h2>
          <p className="suave">
            Sin cuenta puedes jugar el reto, pero el XP, la racha y las misiones necesitan una
            cuenta.
          </p>
          <div className="hilera">
            <Link to="/ingreso" className="boton-principal">
              Ingresar o crear cuenta
            </Link>
            <Link to="/reto" className="boton">
              Jugar sin cuenta
            </Link>
          </div>
        </section>
      )}

      {usuario && !progreso && (
        <div className="datos-juego" aria-busy="true">
          <div className="esqueleto esqueleto-dato" />
          <div className="esqueleto esqueleto-dato" />
          <div className="esqueleto esqueleto-dato" />
        </div>
      )}

      {progreso && (
        <>
          <div className="datos-juego">
            <div className="tarjeta dato-juego dato-racha">
              <IconoFuego tamano={30} />
              <strong>{progreso.racha}</strong>
              <span className="nota">
                {progreso.racha === 1 ? 'día seguido' : 'días seguidos'}
                {!progreso.activo_hoy && progreso.racha > 0 && ' · ¡no la pierdas hoy!'}
              </span>
            </div>
            <div className="tarjeta dato-juego dato-xp">
              <IconoRayo tamano={30} />
              <strong>{progreso.xp}</strong>
              <span className="nota">XP en total</span>
            </div>
            <Link to="/reto" className="tarjeta dato-juego dato-reto">
              <IconoTrofeo tamano={30} />
              <strong>Jugar un reto</strong>
              <span className="nota">10 canciones · 3 vidas</span>
            </Link>
          </div>
          <Misiones misiones={progreso.misiones} />
        </>
      )}

      <Clasificacion />
    </div>
  )
}
