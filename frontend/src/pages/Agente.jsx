import { useEffect, useRef, useState } from 'react'

import { conversarConAgente } from '../api/cliente.js'
import {
  IconoAlerta,
  IconoBuscar,
  IconoDisco,
  IconoEnviar,
  IconoNota,
  IconoNube,
  IconoReintentar,
  IconoTexto,
} from '../components/Iconos.jsx'

const MAX_MENSAJES = 10 // agente.max_mensajes en params.yaml
const MAX_CARACTERES = 1000 // agente.max_caracteres en params.yaml

// Cuatro de los cinco casos de prueba del informe, para repetir la demostración con un clic.
// El quinto (servicio caído) se prueba apagando la API.
const EJEMPLOS = [
  {
    caso: 'Identificar',
    texto: 'Busco la canción que dice: a ella le gusta la gasolina, dame más gasolina',
    Icono: IconoNota,
  },
  { caso: 'Catálogo', texto: '¿Qué canciones de Maná tienen?', Icono: IconoBuscar },
  { caso: 'Falta información', texto: 'Ayúdame a encontrar una canción', Icono: IconoTexto },
  { caso: 'Fuera de alcance', texto: '¿Qué clima hace hoy en Santa Cruz?', Icono: IconoNube },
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

const PASOS = {
  router: 'Router',
  decision: 'Decisión',
  herramienta: 'Herramienta',
  limite: 'Límite',
  error: 'Error',
  respuesta: 'Fin',
}

const porcentaje = (p) => `${Math.round(p * 100)} %`

function resumirResultado(resultado) {
  if (resultado.error) return `error: ${resultado.error}`
  if ('titulo' in resultado) {
    const baja = resultado.confianza_baja ? ' (confianza baja)' : ''
    return `${resultado.titulo} · ${resultado.artista} · ${porcentaje(resultado.probabilidad)}${baja}`
  }
  if ('encontradas' in resultado) {
    return `${resultado.encontradas} de ${resultado.total_catalogo} canciones`
  }
  return JSON.stringify(resultado)
}

function describirPaso(paso) {
  switch (paso.tipo) {
    case 'router':
      return `${RUTAS[paso.ruta] ?? paso.ruta}: ${paso.motivo}`
    case 'decision':
      if (paso.accion === 'herramienta') return `Llamar a ${paso.herramienta}`
      return paso.accion === 'responder' ? 'Responder al usuario' : 'Pedir más información'
    case 'herramienta': {
      const argumentos = Object.values(paso.argumentos).join(', ')
      return `${paso.nombre}(«${argumentos}») → ${resumirResultado(paso.resultado)}`
    }
    case 'limite':
      return `Se alcanzó el máximo de ${paso.maximo} herramientas`
    case 'error':
      return `Falló el ${paso.origen}: ${paso.detalle}`
    default:
      return ACCIONES[paso.accion]?.texto ?? paso.accion
  }
}

// Gemini responde con un poco de Markdown: negritas, cursivas y listas. Se dibuja con
// elementos de React, sin insertar HTML.
function enLinea(texto) {
  return texto.split(/(\*\*[^*]+\*\*|\*[^*\s][^*]*\*)/g).map((parte, i) => {
    if (/^\*\*[^*]+\*\*$/.test(parte)) return <strong key={i}>{parte.slice(2, -2)}</strong>
    if (/^\*[^*]+\*$/.test(parte)) return <em key={i}>{parte.slice(1, -1)}</em>
    return parte
  })
}

function TextoConFormato({ texto }) {
  const bloques = []
  for (const linea of texto.split('\n')) {
    const numerada = linea.match(/^\s*\d+[.)]\s+(.*)$/)
    const vineta = linea.match(/^\s*[-*•]\s+(.*)$/)
    const tipo = numerada ? 'ol' : vineta ? 'ul' : 'p'
    const contenido = (numerada ?? vineta)?.[1] ?? linea
    const ultimo = bloques.at(-1)
    if (tipo !== 'p' && ultimo?.tipo === tipo) ultimo.lineas.push(contenido)
    else if (contenido.trim()) bloques.push({ tipo, lineas: [contenido] })
  }
  return (
    <div className="texto-agente">
      {bloques.map(({ tipo, lineas }, i) => {
        if (tipo === 'p') return <p key={i}>{enLinea(lineas[0])}</p>
        const Lista = tipo
        return (
          <Lista key={i}>
            {lineas.map((l, j) => (
              <li key={j}>{enLinea(l)}</li>
            ))}
          </Lista>
        )
      })}
    </div>
  )
}

function TarjetaCancion({ resultado }) {
  return (
    <div className="cancion-agente">
      <span className="cancion-agente-icono">
        <IconoDisco tamano={22} />
      </span>
      <div className="cancion-agente-datos">
        <div className="hilera-separada">
          <span className="ceja ceja-suave">Resultado del clasificador</span>
          {resultado.confianza_baja && <span className="pill pill-aviso">Confianza baja</span>}
        </div>
        <strong className="cancion-agente-titulo">{resultado.titulo}</strong>
        <span className="suave">{resultado.artista}</span>
        <div className="cancion-agente-probabilidad">
          <span className="barra">
            <span style={{ width: `${Math.max(resultado.probabilidad * 100, 2)}%` }} />
          </span>
          <span className="nota">
            <b>{porcentaje(resultado.probabilidad)}</b> de probabilidad
          </span>
        </div>
      </div>
    </div>
  )
}

function Registro({ datos }) {
  const accion = ACCIONES[datos.accion]
  const total = datos.pasos.at(-1)?.segundos ?? 0
  const modelo = datos.pasos.findLast((p) => p.modelo)?.modelo
  const herramientas = datos.pasos.filter((p) => p.tipo === 'herramienta').length
  return (
    <div className="pila-chica registro-pie">
      <div className="hilera hilera-pills">
        {datos.ruta && <span className="pill pill-neutra">{RUTAS[datos.ruta]}</span>}
        <span className={`pill ${accion.clase}`}>{accion.texto}</span>
        <span className="nota">
          {herramientas} {herramientas === 1 ? 'herramienta' : 'herramientas'} ·{' '}
          {total.toFixed(1)} s
        </span>
      </div>
      <details className="registro-agente">
        <summary>
          Cómo lo decidió{modelo && ` · ${modelo}`} · registro {datos.id}
        </summary>
        <ol className="linea-tiempo">
          {datos.pasos.map((paso, i) => (
            <li key={i} className={`paso paso-${paso.tipo}`}>
              <span className="paso-tipo">{PASOS[paso.tipo] ?? paso.tipo}</span>
              <span className="paso-texto">{describirPaso(paso)}</span>
              <span className="paso-tiempo">{paso.segundos.toFixed(2)} s</span>
            </li>
          ))}
        </ol>
      </details>
    </div>
  )
}

function Avatar() {
  return (
    <span className="avatar-agente" aria-hidden="true">
      <IconoNota tamano={16} />
    </span>
  )
}

function Pensando() {
  const [segundos, setSegundos] = useState(0)
  useEffect(() => {
    const inicio = Date.now()
    const reloj = setInterval(() => setSegundos(Math.floor((Date.now() - inicio) / 1000)), 1000)
    return () => clearInterval(reloj)
  }, [])
  return (
    <li className="mensaje-agente" aria-live="polite">
      <Avatar />
      <div className="burbuja burbuja-agente">
        <span className="hilera hilera-pensando">
          <span className="puntos" aria-hidden="true">
            <span />
            <span />
            <span />
          </span>
          <span className="suave">Pensando… {segundos} s</span>
        </span>
        {segundos >= 15 && (
          <span className="nota">
            Gemini está tardando. Si un modelo está saturado, el agente prueba el siguiente.
          </span>
        )}
      </div>
    </li>
  )
}

export default function Agente() {
  const [mensajes, setMensajes] = useState([])
  const [texto, setTexto] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [error, setError] = useState('')
  const final = useRef(null)
  const campo = useRef(null)

  useEffect(() => {
    if (mensajes.length || enviando) final.current?.scrollIntoView({ block: 'nearest' })
  }, [mensajes, enviando, error])

  async function pedir(conversacion) {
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

  function enviar(contenido) {
    const limpio = contenido.trim()
    if (!limpio || enviando) return
    const conversacion = [...mensajes, { rol: 'usuario', texto: limpio }]
    setMensajes(conversacion)
    setTexto('')
    pedir(conversacion)
  }

  function alEnviar(evento) {
    evento.preventDefault()
    enviar(texto)
  }

  function nuevaConversacion() {
    setMensajes([])
    setError('')
    campo.current?.focus()
  }

  // Tras la respuesta el campo vuelve a habilitarse: se le devuelve el foco para seguir.
  useEffect(() => {
    if (!enviando && mensajes.length) campo.current?.focus()
  }, [enviando, mensajes.length])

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

      <section className="tarjeta chat-tarjeta" aria-label="Conversación">
        <div className="chat-cabecera">
          <span className="hilera hilera-agente">
            <Avatar />
            <span className="pila-minima">
              <strong>Agente Musiq</strong>
              <span className="nota">Gemini + el clasificador del primer parcial</span>
            </span>
          </span>
          <button
            type="button"
            className="enlace"
            onClick={nuevaConversacion}
            disabled={enviando || mensajes.length === 0}
          >
            Nueva conversación
          </button>
        </div>

        <div className="chat-cuerpo">
          {mensajes.length === 0 && !enviando && (
            <div className="pila-chica">
              <p className="nota">Prueba uno de los casos del informe:</p>
              <div className="ejemplos-agente">
                {EJEMPLOS.map(({ caso, texto: ejemplo, Icono }) => (
                  <button
                    key={ejemplo}
                    type="button"
                    className="ejemplo-agente"
                    onClick={() => enviar(ejemplo)}
                  >
                    <span className="ejemplo-agente-caso">
                      <Icono tamano={16} />
                      {caso}
                    </span>
                    <span>{ejemplo}</span>
                  </button>
                ))}
              </div>
            </div>
          )}

          <ol className="chat-agente">
            {mensajes.map((mensaje, i) =>
              mensaje.rol === 'usuario' ? (
                <li key={i} className="burbuja burbuja-usuario">
                  <p>{mensaje.texto}</p>
                </li>
              ) : (
                <li key={i} className="mensaje-agente">
                  <Avatar />
                  <div className="burbuja burbuja-agente">
                    <TextoConFormato texto={mensaje.texto} />
                    {mensaje.datos.accion === 'responder' && mensaje.datos.resultado?.titulo && (
                      <TarjetaCancion resultado={mensaje.datos.resultado} />
                    )}
                    <Registro datos={mensaje.datos} />
                  </div>
                </li>
              ),
            )}
            {enviando && <Pensando />}
          </ol>

          {error && (
            <div role="alert" className="aviso-agente">
              <IconoAlerta tamano={20} />
              <span className="error">{error}</span>
              <button type="button" className="boton boton-chico" onClick={() => pedir(mensajes)}>
                <IconoReintentar tamano={16} />
                Reintentar
              </button>
            </div>
          )}
          <div ref={final} />
        </div>

        <form className="redactor" onSubmit={alEnviar}>
          <label htmlFor="mensaje-agente" className="oculto">
            Tu mensaje
          </label>
          <div className="redactor-caja">
            <textarea
              id="mensaje-agente"
              ref={campo}
              className="redactor-campo"
              rows={2}
              maxLength={MAX_CARACTERES}
              value={texto}
              onChange={(e) => setTexto(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) alEnviar(e)
              }}
              placeholder="Por ejemplo: una que dice «dame más gasolina»"
              disabled={enviando}
            />
            <button
              type="submit"
              className="boton-enviar"
              aria-label="Enviar"
              disabled={enviando || !texto.trim()}
            >
              <IconoEnviar tamano={20} />
            </button>
          </div>
          <div className="hilera-separada redactor-pie">
            <span>Enter para enviar · Shift + Enter para otra línea</span>
            <span>
              {texto.length}/{MAX_CARACTERES}
            </span>
          </div>
        </form>
      </section>
    </div>
  )
}
