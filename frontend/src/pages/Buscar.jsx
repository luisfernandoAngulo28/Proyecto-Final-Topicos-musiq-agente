import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import { predecir } from '../api/cliente.js'
import { estadoDeBusqueda } from '../busqueda.js'
import { IconoBuscar, IconoSubir } from '../components/Iconos.jsx'
import Microfono from '../components/Microfono.jsx'
import UltimasBusquedas from '../components/UltimasBusquedas.jsx'
import { useSesion } from '../sesion/SesionContext.jsx'

// Como el saludo de Spotify: cambia según la hora y usa el primer nombre si hay sesión.
function saludo(usuario) {
  const hora = new Date().getHours()
  const base = hora < 12 ? 'Buenos días' : hora < 19 ? 'Buenas tardes' : 'Buenas noches'
  return usuario ? `${base}, ${usuario.nombre.split(' ')[0]}` : base
}

function etiquetaDePalabras(texto) {
  const limpio = texto.trim()
  if (!limpio) return '0 palabras'
  const palabras = limpio.split(/\s+/).length
  return palabras === 1 ? '1 palabra' : `${palabras} palabras`
}

export default function Buscar() {
  const [texto, setTexto] = useState('')
  const [porVoz, setPorVoz] = useState(false)
  const [escuchando, setEscuchando] = useState(false)
  const [buscando, setBuscando] = useState(false)
  const [error, setError] = useState('')
  const { usuario } = useSesion()
  const navigate = useNavigate()
  const campo = useRef(null)

  // Mientras se dicta, que se vea siempre lo último que se escuchó.
  useEffect(() => {
    if (escuchando) campo.current.scrollTop = campo.current.scrollHeight
  }, [texto, escuchando])

  // Las reglas del texto (vacío, 3 palabras, 1000 caracteres) las valida la API.
  async function buscar() {
    const origen = porVoz ? 'voz' : 'texto'
    setBuscando(true)
    setError('')
    try {
      const resultado = await predecir(texto, origen)
      navigate('/resultado', {
        state: estadoDeBusqueda(texto.trim(), origen, resultado, usuario),
      })
    } catch (e) {
      setError(e.message)
      setBuscando(false)
    }
  }

  function alEscribir(nuevo) {
    setTexto(nuevo)
    setError('')
    if (!nuevo) setPorVoz(false)
  }

  function alTranscribir(nuevo) {
    setTexto(nuevo)
    setError('')
    setPorVoz(true)
  }

  function alEnviar(evento) {
    evento.preventDefault()
    if (!buscando && !escuchando) buscar()
  }

  function alPresionarTecla(evento) {
    // Enter busca; Mayús + Enter baja de línea.
    if (evento.key === 'Enter' && !evento.shiftKey) alEnviar(evento)
  }

  return (
    <div className="columna-media pila-grande">
      <header className="pila-chica">
        <span className="ceja">{saludo(usuario)}</span>
        <h1 className="titulo titulo-portada">¿Qué canción es?</h1>
        <p className="entrada">
          Escribe o canta un pedazo de la letra y te decimos cómo se llama y quién la canta.
        </p>
      </header>

      <section className="tarjeta pila" aria-label="Buscar una canción">
        <Microfono
          texto={texto}
          escuchando={escuchando}
          alCambiarEscucha={setEscuchando}
          alTranscribir={alTranscribir}
        />

        <form className="pila" onSubmit={alEnviar}>
          <div className="pila-chica">
            <label htmlFor="fragmento" className="etiqueta">
              Fragmento de la letra
            </label>
            <textarea
              ref={campo}
              id="fragmento"
              className="campo"
              rows="3"
              placeholder="Escríbelo aquí o usa el micrófono. Por ejemplo: guardé tu risa en una caja azul"
              value={texto}
              onChange={(evento) => alEscribir(evento.target.value)}
              onKeyDown={alPresionarTecla}
              readOnly={escuchando}
            />
            <div className="ayuda-campo">
              <span>Mínimo 3 palabras, máximo 1.000 caracteres</span>
              <span>{etiquetaDePalabras(texto)}</span>
            </div>
            {error && (
              <p role="alert" className="error">
                {error}
              </p>
            )}
          </div>
          <div className="hilera">
            <button type="submit" className="boton-principal" disabled={buscando || escuchando}>
              <IconoBuscar tamano={20} grosor={2.4} />
              {buscando ? 'Buscando…' : 'Buscar canción'}
            </button>
            {texto && !escuchando && (
              <button type="button" className="boton" onClick={() => alEscribir('')}>
                Borrar
              </button>
            )}
            <span className="nota">
              {usuario ? 'Se guardará en tu historial.' : 'No necesitas cuenta para buscar.'}
            </span>
          </div>
        </form>
      </section>

      <UltimasBusquedas />

      <Link to="/archivo" className="tarjeta tarjeta-chica tarjeta-enlace tarjeta-archivo">
        <span className="icono-en-caja">
          <IconoSubir tamano={22} />
        </span>
        <span className="pila-minima">
          <span className="subtitulo subtitulo-chico">¿Tienes varios fragmentos?</span>
          <span className="suave">Sube un .csv o .txt y búscalos todos a la vez.</span>
        </span>
        <strong>Subir archivo →</strong>
      </Link>
    </div>
  )
}
