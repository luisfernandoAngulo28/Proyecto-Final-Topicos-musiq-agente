import { useEffect } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'

import { anchoDeBarra, guardarUltimaCancion, porcentaje } from '../busqueda.js'
import Caratula from '../components/Caratula.jsx'
import EraEsta from '../components/EraEsta.jsx'
import { IconoAlerta, IconoAtras } from '../components/Iconos.jsx'

const NOMBRE_DEL_ORIGEN = { texto: 'Texto', voz: 'Voz', archivo: 'Archivo' }

const simplificar = (palabra) =>
  palabra
    .toLowerCase()
    .normalize('NFD')
    .replace(/[^a-z]/g, '')

// Marca las palabras de la frase que también están en lo que escribió el usuario. Es solo
// para resaltar: el parecido real lo calcula el modelo.
function FraseConCoincidencias({ frase, texto }) {
  const delUsuario = new Set(texto.split(/\s+/).map(simplificar).filter(Boolean))
  return (
    <p>
      {frase
        .split(/(\s+)/)
        .map((parte, i) =>
          delUsuario.has(simplificar(parte)) ? <mark key={i}>{parte}</mark> : parte,
        )}
    </p>
  )
}

export default function Resultado() {
  const { state: busqueda, pathname } = useLocation()
  const navigate = useNavigate()

  // La barra de abajo muestra la última canción, para volver a ella desde cualquier pestaña.
  useEffect(() => {
    if (busqueda) guardarUltimaCancion(busqueda)
  }, [busqueda])

  if (!busqueda) {
    return (
      <section className="tarjeta pila">
        <h1 className="titulo">Todavía no buscaste ninguna canción</h1>
        <p className="parrafo suave">Escribe o canta un fragmento y aquí verás el resultado.</p>
        <div>
          <Link to="/" className="boton-principal">
            Buscar una canción
          </Link>
        </div>
      </section>
    )
  }

  const { texto, origen, resultado } = busqueda
  const baja = Boolean(resultado.confianza_baja)
  const palabras = texto.split(/\s+/).length

  // Se guarda en location.state para que siga ahí al volver atrás o recargar.
  function alResponder(cambios) {
    navigate(pathname, { replace: true, state: { ...busqueda, ...cambios } })
  }

  return (
    <div className="pila-grande">
      <div className="hilera-separada">
        <Link to="/" className="enlace">
          <IconoAtras />
          Buscar otra
        </Link>
        {resultado.pasos && (
          <Link to="/analizar" state={busqueda} className="enlace">
            Ver cómo se analizó el fragmento →
          </Link>
        )}
      </div>

      <section className="tarjeta tarjeta-chica hilera-separada" aria-label="Lo que buscaste">
        <div>
          <span className="ceja ceja-suave">Buscaste</span>
          <div className="buscaste">«{texto}»</div>
        </div>
        <span className="pill pill-neutra">
          {NOMBRE_DEL_ORIGEN[origen]} · {palabras} {palabras === 1 ? 'palabra' : 'palabras'}
        </span>
      </section>

      {baja && (
        <div role="status" className="aviso">
          <IconoAlerta tamano={24} />
          <div className="pila-chica">
            <div>
              <strong>No la reconozco con seguridad</strong>
              Ninguna canción se parece lo suficiente. ¿Será alguna de estas? Prueba también con un
              fragmento más largo.
            </div>
            <div>
              <Link to="/agente" state={{ textoInicial: texto }} className="enlace">
                Seguir buscando con el Agente →
              </Link>
            </div>
          </div>
        </div>
      )}

      <section className="tarjeta pila-grande" aria-labelledby="titulo-cancion">
        <div className="cancion">
          <Caratula titulo={resultado.titulo} artista={resultado.artista} />
          <div className="cancion-datos pila-chica">
            <span className="ceja">{baja ? 'La más parecida' : 'La canción más probable'}</span>
            <h1 id="titulo-cancion" className="titulo titulo-cancion">
              {resultado.titulo}
            </h1>
            <span className="artista">{resultado.artista}</span>
            <div className="probabilidad">
              <span className="barra">
                <span style={{ width: anchoDeBarra(resultado.probabilidad) }} />
              </span>
              <span>
                <b>{porcentaje(resultado.probabilidad)}</b> de probabilidad
              </span>
            </div>
          </div>
        </div>

        <div className="frase pila-chica">
          <span className="ceja ceja-suave">La frase del catálogo que más se parece</span>
          {resultado.frase ? (
            <FraseConCoincidencias frase={resultado.frase} texto={texto} />
          ) : (
            <p className="suave">Tu fragmento no comparte ninguna palabra con esta canción.</p>
          )}
          <span className="nota">
            Resaltadas, las palabras que coinciden con tu fragmento. Por derechos de autor, nunca
            mostramos la letra completa.
          </span>
        </div>

        <EraEsta busqueda={busqueda} alResponder={alResponder} />
      </section>

      <section className="tarjeta pila" aria-labelledby="otras-candidatas">
        <h2 id="otras-candidatas" className="subtitulo">
          Otras candidatas
        </h2>
        <ol className="candidatas">
          {resultado.candidatas.slice(1).map((candidata, i) => (
            <li key={`${candidata.titulo} ${candidata.artista}`} className="candidata">
              <span className="candidata-numero">{i + 2}</span>
              <span className="candidata-cancion">
                <Caratula titulo={candidata.titulo} artista={candidata.artista} tamano="mini" />
                <span>
                  <b>{candidata.titulo}</b> · {candidata.artista}
                </span>
              </span>
              <span className="barra barra-chica">
                <span style={{ width: anchoDeBarra(candidata.probabilidad) }} />
              </span>
              <span className="candidata-valor">{porcentaje(candidata.probabilidad)}</span>
            </li>
          ))}
        </ol>
      </section>
    </div>
  )
}
