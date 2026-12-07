import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import { verHistorial } from '../api/cliente.js'
import { estadoDesdeHistorial } from '../busqueda.js'
import { useSesion } from '../sesion/SesionContext.jsx'
import Caratula from './Caratula.jsx'

function EstadoRespuesta({ respuesta }) {
  if (respuesta === true) return <span className="pill pill-ok">Acertó</span>
  if (respuesta === false) return <span className="pill pill-aviso">No era</span>
  return <span className="pill pill-neutra">Sin responder</span>
}

export default function UltimasBusquedas() {
  const { usuario } = useSesion()
  const [busquedas, setBusquedas] = useState([])
  const [error, setError] = useState('')

  useEffect(() => {
    if (!usuario) return undefined
    let vigente = true
    verHistorial({ limite: 8 })
      .then((historial) => vigente && setBusquedas(historial.busquedas))
      .catch((e) => vigente && setError(e.message))
    return () => {
      vigente = false
    }
  }, [usuario])

  return (
    <section className="pila" aria-labelledby="ultimas-busquedas">
      <div className="hilera-separada">
        <h2 id="ultimas-busquedas" className="subtitulo">
          Tus últimas búsquedas
        </h2>
        {usuario && (
          <Link to="/historial" className="enlace">
            Ver todo
          </Link>
        )}
      </div>

      {!usuario && (
        <div className="tarjeta tarjeta-chica hilera-separada">
          <p className="parrafo suave">
            Ingresa para guardar tus búsquedas y responder «¿Era esta?».
          </p>
          <Link to="/ingreso" className="boton boton-chico">
            Ingresar
          </Link>
        </div>
      )}

      {usuario && error && <p className="error">{error}</p>}

      {usuario && !error && busquedas.length === 0 && (
        <p className="parrafo suave">
          Todavía no tienes búsquedas. Busca una canción y aparecerá aquí.
        </p>
      )}

      {usuario && busquedas.length > 0 && (
        <ul className="estante">
          {busquedas.map((busqueda) => (
            <li key={busqueda.id}>
              <Link
                to="/resultado"
                state={estadoDesdeHistorial(busqueda, usuario)}
                className="tarjeta-cancion"
              >
                <Caratula titulo={busqueda.titulo} artista={busqueda.artista} tamano="estante" />
                <strong className="tarjeta-cancion-titulo">{busqueda.titulo}</strong>
                <span className="tarjeta-cancion-artista">{busqueda.artista}</span>
                <EstadoRespuesta respuesta={busqueda.respuesta} />
              </Link>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
