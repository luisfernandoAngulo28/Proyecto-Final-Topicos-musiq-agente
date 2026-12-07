import { useEffect, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'

import { EVENTO_ULTIMA, leerUltimaCancion, olvidarUltimaCancion, porcentaje } from '../busqueda.js'
import Caratula from './Caratula.jsx'
import { IconoEquis } from './Iconos.jsx'

// Barra fija abajo, como la del reproductor de Spotify: la última canción identificada queda a
// un clic desde cualquier pestaña. En la pantalla de resultado no hace falta.
export default function BarraUltimaCancion() {
  const { pathname } = useLocation()
  const [ultima, setUltima] = useState(leerUltimaCancion)

  useEffect(() => {
    const actualizar = () => setUltima(leerUltimaCancion())
    window.addEventListener(EVENTO_ULTIMA, actualizar)
    window.addEventListener('storage', actualizar)
    return () => {
      window.removeEventListener(EVENTO_ULTIMA, actualizar)
      window.removeEventListener('storage', actualizar)
    }
  }, [])

  if (!ultima || pathname === '/resultado' || pathname === '/reto') return null
  const { resultado } = ultima

  return (
    <>
      <div className="barra-ultima-espacio" aria-hidden="true" />
      <aside className="barra-ultima" aria-label="Última canción identificada">
        <div className="barra-ultima-contenido">
          <Caratula titulo={resultado.titulo} artista={resultado.artista} tamano="mini" />
          <div className="barra-ultima-datos">
            <strong>{resultado.titulo}</strong>
            <span>{resultado.artista}</span>
          </div>
          <span className="pill pill-ok barra-ultima-probabilidad">
            {porcentaje(resultado.probabilidad)}
          </span>
          <Link to="/resultado" state={ultima} className="boton boton-chico">
            Ver resultado
          </Link>
          <button
            type="button"
            className="boton-tema"
            onClick={olvidarUltimaCancion}
            aria-label="Quitar la última canción"
            title="Quitar"
          >
            <IconoEquis tamano={16} />
          </button>
        </div>
      </aside>
    </>
  )
}
