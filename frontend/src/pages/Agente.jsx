import { useState } from 'react'

import { conversarConAgente } from '../api/cliente.js'

const MAX_MENSAJES = 10 // agente.max_mensajes en params.yaml

// Los cinco casos de prueba del informe, para repetir la demostración con un clic.
const EJEMPLOS = [
  'Busco la canción que dice: a ella le gusta la gasolina, dame más gasolina',
  '¿Qué canciones de Maná tienen?',
  'Ayúdame a encontrar una canción',
  '¿Qué clima hace hoy en Santa Cruz?',
]

const RUTAS = {
  identificar: 'Identificar canción',
  catalogo: 'Catálogo',
  fuera_de_alcance: 'Fuera de alcance',
}

const ACCIONES = {
  responder: { texto: 'Respondió', clase: 'pill-ok' },
  pedir_informacion: { texto: 'Pidió más información', clase: 'pill-aviso' },
  limite: { texto: 'Llegó al límite', clase: 'pill-aviso' },
  error: { texto: 'Error', clase: 'pill-neutra' },
}

function describirPaso(paso) {
  switch (paso.tipo) {
    case 'router':
      return `Router → ${RUTAS[paso.ruta] ?? paso.ruta}: ${paso.motivo}`
    case 'decision':
      return paso.accion === 'herramienta'
        ? `Decide llamar a ${paso.herramienta}`
        : `Decide ${paso.accion === 'responder' ? 'responder' : 'pedir más información'}`
    case 'herramienta':
      return `${paso.nombre}(${JSON.stringify(paso.argumentos)}) → ${JSON.stringify(paso.resultado)}`
    case 'limite':
      return `Límite de ${paso.maximo} herramientas alcanzado`
    case 'error':
      return `Error del ${paso.origen}: ${paso.detalle}`
    default:
      return `Fin: ${paso.accion}`
  }
}

function Registro({ datos }) {
  const accion = ACCIONES[datos.accion]
  return (
    <div className="pila-chica">
      <div className="hilera">
        {datos.ruta && <span className="pill pill-neutra">{RUTAS[datos.ruta]}</span>}
        <span className={`pill ${accion.clase}`}>{accion.texto}</span>
      </div>
      <details className="registro-agente">
        <summary>Registro de la ejecución · {datos.id}</summary>
        <ol>
          {datos.pasos.map((paso, i) => (
            <li key={i}>
              <span className="suave">{paso.segundos.toFixed(2)} s</span> {describirPaso(paso)}
            </li>
          ))}
        </ol>
      </details>
    </div>
  )
}

export default function Agente() {
  const [mensajes, setMensajes] = useState([])
  const [texto, setTexto] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [error, setError] = useState('')

  async function enviar(contenido) {
    const limpio = contenido.trim()
    if (!limpio || enviando) return
    const conversacion = [...mensajes, { rol: 'usuario', texto: limpio }]
    setMensajes(conversacion)
    setTexto('')
    setError('')
    setEnviando(true)
    try {
      const enviados = conversacion
        .slice(-MAX_MENSAJES)
        .map(({ rol, texto: t }) => ({ rol, texto: t }))
      const datos = await conversarConAgente(enviados)
      setMensajes([...conversacion, { rol: 'agente', texto: datos.respuesta, datos }])
    } catch (e) {
      setError(e.message)
    } finally {
      setEnviando(false)
    }
  }

  function alEnviar(evento) {
    evento.preventDefault()
    enviar(texto)
  }

  return (
    <div className="pila-grande">
      <header className="pila-chica">
        <span className="ceja">Proyecto final · agente de IA</span>
        <h1 className="titulo">Encuentra tu canción conversando</h1>
        <p className="entrada">
          Cuéntale al agente lo que recuerdas. Decide si identifica la canción con el
          clasificador, consulta el catálogo o te pide más letra.
        </p>
      </header>

      <section className="tarjeta pila" aria-label="Conversación">
        {mensajes.length === 0 && (
          <div className="pila-chica">
            <p className="nota">Prueba con uno de estos pedidos:</p>
            <div className="hilera ejemplos-agente">
              {EJEMPLOS.map((ejemplo) => (
                <button
                  key={ejemplo}
                  type="button"
                  className="boton boton-chico"
                  onClick={() => enviar(ejemplo)}
                >
                  {ejemplo}
                </button>
              ))}
            </div>
          </div>
        )}

        <ol className="chat-agente">
          {mensajes.map((mensaje, i) => (
            <li key={i} className={`burbuja burbuja-${mensaje.rol}`}>
              <p>{mensaje.texto}</p>
              {mensaje.datos && <Registro datos={mensaje.datos} />}
            </li>
          ))}
          {enviando && <li className="burbuja burbuja-agente suave">Pensando…</li>}
        </ol>

        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}

        <form className="pila-chica" onSubmit={alEnviar}>
          <label htmlFor="mensaje-agente" className="oculto">
            Tu mensaje
          </label>
          <textarea
            id="mensaje-agente"
            className="campo"
            rows={2}
            maxLength={1000}
            value={texto}
            onChange={(e) => setTexto(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) alEnviar(e)
            }}
            placeholder="Por ejemplo: una que dice «dame más gasolina»"
            disabled={enviando}
          />
          <div className="hilera-separada">
            <button
              type="button"
              className="enlace"
              onClick={() => setMensajes([])}
              disabled={enviando || mensajes.length === 0}
            >
              Nueva conversación
            </button>
            <button type="submit" className="boton-principal" disabled={enviando || !texto.trim()}>
              Enviar
            </button>
          </div>
        </form>
      </section>
    </div>
  )
}
