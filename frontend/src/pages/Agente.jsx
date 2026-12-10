import { useEffect, useRef, useState } from 'react'
import { useLocation } from 'react-router-dom'

import { conversarConAgenteEnVivo } from '../api/cliente.js'
import { anchoDeBarra, porcentaje } from '../busqueda.js'
import { IconoMicrofono } from '../components/Iconos.jsx'
import Caratula from '../components/Caratula.jsx'
import FlujoAgente from '../components/FlujoAgente.jsx'
import Microfono from '../components/Microfono.jsx'

const MAX_MENSAJES = 10 // agente.max_mensajes en params.yaml
const MAX_CARACTERES = 1000
const CLAVE_SESION = 'musiq.agente.mensajes'

// Los casos de prueba del informe, para repetir la demostración con un clic.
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

function cargarMensajesGuardados() {
  try {
    const guardado = sessionStorage.getItem(CLAVE_SESION)
    const lista = guardado ? JSON.parse(guardado) : []
    return Array.isArray(lista) ? lista : []
  } catch {
    return []
  }
}

// Gemini responde con un poco de Markdown: **negrita** y *cursiva*. Se dibuja con React,
// sin insertar HTML.
function TextoFormateado({ texto }) {
  const partes = texto.split(/(\*\*[^*]+\*\*|\*[^*\s][^*]*\*)/g)
  return (
    <p>
      {partes.map((parte, i) => {
        if (/^\*\*[^*]+\*\*$/.test(parte)) return <strong key={i}>{parte.slice(2, -2)}</strong>
        if (/^\*[^*]+\*$/.test(parte)) return <em key={i}>{parte.slice(1, -1)}</em>
        return parte
      })}
    </p>
  )
}

function TarjetaResultado({ resultado }) {
  const baja = Boolean(resultado.confianza_baja)
  return (
    <div className="resultado-agente pila-chica">
      <div className="cancion">
        <Caratula titulo={resultado.titulo} artista={resultado.artista} tamano="chica" />
        <div className="cancion-datos pila-minima">
          <span className="ceja">{baja ? 'Posible coincidencia' : 'Canción identificada'}</span>
          <strong className="resultado-agente-titulo">{resultado.titulo}</strong>
          <span className="suave">{resultado.artista}</span>
          <div className="probabilidad">
            <span className="barra barra-chica">
              <span style={{ width: anchoDeBarra(resultado.probabilidad) }} />
            </span>
            <span>
              <b>{porcentaje(resultado.probabilidad)}</b>
            </span>
          </div>
        </div>
      </div>

      {resultado.frase_parecida && (
        <blockquote className="frase-agente">«{resultado.frase_parecida}»</blockquote>
      )}

      {resultado.candidatas?.length > 0 && (
        <details className="registro-agente">
          <summary>Otras candidatas ({resultado.candidatas.length})</summary>
          <ol>
            {resultado.candidatas.map((c) => (
              <li key={`${c.titulo}-${c.artista}`}>
                <b>{c.titulo}</b> · {c.artista} ({porcentaje(c.probabilidad)})
              </li>
            ))}
          </ol>
        </details>
      )}
    </div>
  )
}

function resumirResultadoHerramienta(resultado) {
  if (!resultado || typeof resultado !== 'object') return String(resultado)
  if (resultado.error) return `error: ${resultado.error}`
  if (resultado.titulo) {
    return `${resultado.titulo} — ${resultado.artista} (${porcentaje(resultado.probabilidad)}${resultado.confianza_baja ? ', confianza baja' : ''})`
  }
  if (typeof resultado.encontradas === 'number') {
    return `${resultado.encontradas} de ${resultado.total_catalogo} canciones`
  }
  return JSON.stringify(resultado)
}

const TIPOS_DE_PASO = {
  router: 'Router',
  aclaracion: 'Aclaración',
  decision: 'Decisión',
  herramienta: 'Herramienta',
  limite: 'Límite',
  error: 'Error',
  respuesta: 'Fin',
}

function describirPaso(paso) {
  switch (paso.tipo) {
    case 'router':
      return `Eligió «${RUTAS[paso.ruta] ?? paso.ruta}»${
        paso.confianza != null ? ` (confianza ${Math.round(paso.confianza * 100)} %)` : ''
      }: ${paso.motivo}`
    case 'aclaracion':
      return `Confianza ${Math.round(paso.confianza * 100)} % bajo el umbral de ${Math.round(
        paso.umbral * 100,
      )} %: no adivina, pide una aclaración`
    case 'decision':
      return paso.accion === 'herramienta'
        ? `Decide llamar a ${paso.herramienta}`
        : `Decide ${paso.accion === 'responder' ? 'responder' : 'pedir más información'}`
    case 'herramienta': {
      const args = Object.entries(paso.argumentos || {})
        .map(([k, v]) => `${k}: "${v}"`)
        .join(', ')
      return `${paso.nombre}(${args}) → ${resumirResultadoHerramienta(paso.resultado)}`
    }
    case 'limite':
      return `Límite de ${paso.maximo} herramientas alcanzado`
    case 'error':
      return `Error del ${paso.origen}: ${paso.detalle}`
    default:
      return ACCIONES[paso.accion]?.texto ?? paso.accion
  }
}

// Lo que el agente está haciendo ahora, según el último paso que llegó en vivo.
function actividadActual(pasos) {
  const ultimo = pasos.at(-1)
  if (!ultimo) return 'El router está leyendo tu pedido…'
  if (ultimo.tipo === 'aclaracion') return 'Preparando la pregunta…'
  if (ultimo.tipo === 'router') {
    return ultimo.ruta === 'fuera_de_alcance'
      ? 'Preparando la respuesta…'
      : `El especialista «${RUTAS[ultimo.ruta] ?? ultimo.ruta}» decide qué hacer…`
  }
  if (ultimo.tipo === 'decision' && ultimo.accion === 'herramienta') {
    return `Ejecutando ${ultimo.herramienta}…`
  }
  if (ultimo.tipo === 'herramienta') return 'Gemini analiza el resultado de la herramienta…'
  if (ultimo.tipo === 'decision' && ultimo.accion === 'responder') return 'Redactando la respuesta…'
  return 'Terminando…'
}

// Línea de tiempo del registro: la misma en vivo y al terminar.
function LineaDeTiempo({ pasos, actividad }) {
  return (
    <ol className="linea-tiempo">
      {pasos.map((paso, i) => (
        <li key={i} className={`paso paso-${paso.tipo}`}>
          <span className="paso-tipo">{TIPOS_DE_PASO[paso.tipo] ?? paso.tipo}</span>
          <span className="paso-texto">
            {describirPaso(paso)}
            {paso.modelo && <span className="paso-modelo"> · {paso.modelo}</span>}
          </span>
          <span className="paso-tiempo">{paso.segundos.toFixed(1)} s</span>
        </li>
      ))}
      {actividad && (
        <li className="paso paso-actual">
          <span className="paso-tipo">Ahora</span>
          <span className="paso-texto">{actividad}</span>
          <span className="paso-tiempo" />
        </li>
      )}
    </ol>
  )
}

function Registro({ datos }) {
  const accion = ACCIONES[datos.accion]
  const total = datos.pasos.at(-1)?.segundos ?? 0
  const herramientas = datos.pasos.filter((p) => p.tipo === 'herramienta').length
  return (
    <div className="pila-chica registro-pie">
      <div className="hilera hilera-pills">
        {datos.ruta && <span className="pill pill-neutra">{RUTAS[datos.ruta]}</span>}
        <span className={`pill ${accion.clase}`}>{accion.texto}</span>
        <span className="nota">
          {herramientas} {herramientas === 1 ? 'herramienta' : 'herramientas'} · {total.toFixed(1)}{' '}
          s
          {datos.uso && (
            <>
              {' '}
              · {datos.uso.llamadas_modelo}{' '}
              {datos.uso.llamadas_modelo === 1 ? 'llamada al modelo' : 'llamadas al modelo'}
              {datos.uso.tokens_entrada + datos.uso.tokens_salida > 0 &&
                ` · ${(datos.uso.tokens_entrada + datos.uso.tokens_salida).toLocaleString('es')} tokens`}
            </>
          )}
        </span>
      </div>
      <details className="registro-agente">
        <summary>Cómo lo decidió · registro {datos.id}</summary>
        <FlujoAgente pasos={datos.pasos} terminado accionFinal={datos.accion} />
        <LineaDeTiempo pasos={datos.pasos} />
      </details>
    </div>
  )
}

export default function Agente() {
  const { state } = useLocation()
  const [mensajes, setMensajes] = useState(cargarMensajesGuardados)
  const [texto, setTexto] = useState(() => state?.textoInicial ?? '')
  const [enviando, setEnviando] = useState(false)
  const [segundosEspera, setSegundosEspera] = useState(0)
  const [pasosEnVivo, setPasosEnVivo] = useState([])
  const [error, setError] = useState('')
  const [mostrarVoz, setMostrarVoz] = useState(false)
  const [escuchando, setEscuchando] = useState(false)

  const campoRef = useRef(null)
  const finChatRef = useRef(null)

  useEffect(() => {
    try {
      sessionStorage.setItem(CLAVE_SESION, JSON.stringify(mensajes))
    } catch {
      // Ignora si sessionStorage no está disponible.
    }
  }, [mensajes])

  useEffect(() => {
    finChatRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [mensajes, enviando, pasosEnVivo])

  useEffect(() => {
    if (!enviando) {
      setSegundosEspera(0)
      return undefined
    }
    const id = setInterval(() => setSegundosEspera((s) => s + 1), 1000)
    return () => clearInterval(id)
  }, [enviando])

  async function consultar(conversacion) {
    setError('')
    setPasosEnVivo([])
    setEnviando(true)
    try {
      const enviados = conversacion
        .slice(-MAX_MENSAJES)
        .map(({ rol, texto: t }) => ({ rol, texto: t }))
      const datos = await conversarConAgenteEnVivo(enviados, (paso) =>
        setPasosEnVivo((anteriores) => [...anteriores, paso]),
      )
      setMensajes([...conversacion, { rol: 'agente', texto: datos.respuesta, datos }])
    } catch (e) {
      setError(e.message)
    } finally {
      setEnviando(false)
      setTimeout(() => campoRef.current?.focus(), 0)
    }
  }

  async function enviar(contenido) {
    const limpio = contenido.trim()
    if (!limpio || enviando || escuchando) return
    const conversacion = [...mensajes, { rol: 'usuario', texto: limpio }]
    setMensajes(conversacion)
    setTexto('')
    setMostrarVoz(false)
    await consultar(conversacion)
  }

  function alEnviar(evento) {
    evento.preventDefault()
    enviar(texto)
  }

  function limpiarConversacion() {
    setMensajes([])
    setError('')
    campoRef.current?.focus()
  }

  const ultimoEsUsuario = mensajes.length > 0 && mensajes[mensajes.length - 1].rol === 'usuario'

  return (
    <div className="pila-grande">
      <header className="pila-chica">
        <span className="ceja">Proyecto final · agente de IA</span>
        <h1 className="titulo">Encuentra tu canción conversando</h1>
        <p className="entrada">
          Cuéntale al agente lo que recuerdas. Decide si identifica la canción con el clasificador,
          consulta el catálogo o te pide más letra.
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
                  disabled={enviando}
                >
                  {ejemplo}
                </button>
              ))}
            </div>
          </div>
        )}

        <ol className="chat-agente" aria-live="polite">
          {mensajes.map((mensaje, i) => (
            <li key={i} className={`burbuja burbuja-${mensaje.rol}`}>
              <TextoFormateado texto={mensaje.texto} />
              {mensaje.datos?.resultado && <TarjetaResultado resultado={mensaje.datos.resultado} />}
              {mensaje.datos && <Registro datos={mensaje.datos} />}
            </li>
          ))}
          {enviando && (
            <li role="status" className="burbuja burbuja-agente pensando-en-vivo">
              <span className="hilera indicador-pensando">
                <span className="puntos" aria-hidden="true">
                  <span />
                  <span />
                  <span />
                </span>
                <span className="suave">
                  Pensando… {segundosEspera > 0 ? `(${segundosEspera} s)` : ''}
                </span>
              </span>
              <FlujoAgente pasos={pasosEnVivo} />
              <LineaDeTiempo pasos={pasosEnVivo} actividad={actividadActual(pasosEnVivo)} />
              {segundosEspera >= 15 && pasosEnVivo.length === 0 && (
                <span className="nota">
                  Gemini está tardando. Si un modelo está saturado, el agente prueba el siguiente.
                </span>
              )}
            </li>
          )}
          <li ref={finChatRef} aria-hidden="true" className="oculto" />
        </ol>

        {error && (
          <div role="alert" className="aviso-agente">
            <p className="error">{error}</p>
            {ultimoEsUsuario && !enviando && (
              <button
                type="button"
                className="boton boton-chico"
                onClick={() => consultar(mensajes)}
              >
                Reintentar
              </button>
            )}
          </div>
        )}

        {mostrarVoz && (
          <Microfono
            texto={texto}
            escuchando={escuchando}
            alCambiarEscucha={setEscuchando}
            alTranscribir={(nuevo) => setTexto(nuevo.slice(0, MAX_CARACTERES))}
          />
        )}

        <form className="pila-chica" onSubmit={alEnviar}>
          <label htmlFor="mensaje-agente" className="oculto">
            Tu mensaje
          </label>
          <textarea
            ref={campoRef}
            id="mensaje-agente"
            className="campo"
            rows={2}
            maxLength={MAX_CARACTERES}
            value={texto}
            onChange={(e) => setTexto(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) alEnviar(e)
            }}
            placeholder="Por ejemplo: una que dice «dame más gasolina»"
            aria-describedby="ayuda-mensaje-agente"
            readOnly={escuchando}
            disabled={enviando}
          />
          <div id="ayuda-mensaje-agente" className="ayuda-campo">
            <span>
              {mensajes.length >= MAX_MENSAJES
                ? `Se envían los últimos ${MAX_MENSAJES} mensajes`
                : 'Enter envía · Mayús + Enter baja de línea'}
            </span>
            <span>
              {texto.length} / {MAX_CARACTERES}
            </span>
          </div>
          <div className="hilera-separada">
            <div className="hilera">
              <button
                type="button"
                className="boton boton-chico"
                onClick={() => setMostrarVoz((v) => !v)}
                aria-pressed={mostrarVoz}
                disabled={enviando || escuchando}
              >
                <IconoMicrofono tamano={16} />
                {mostrarVoz ? 'Ocultar voz' : 'Dictar por voz'}
              </button>
              <button
                type="button"
                className="enlace"
                onClick={limpiarConversacion}
                disabled={enviando || escuchando || (mensajes.length === 0 && !error)}
              >
                Nueva conversación
              </button>
            </div>
            <button
              type="submit"
              className="boton-principal"
              disabled={enviando || escuchando || !texto.trim()}
            >
              Enviar
            </button>
          </div>
        </form>
      </section>
    </div>
  )
}
