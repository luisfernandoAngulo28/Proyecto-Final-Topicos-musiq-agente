// Cliente de la API: arma los pedidos y convierte los errores en mensajes para mostrar.
// Las rutas, los cuerpos y los errores están en la documentación de la API.

const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'
const CLAVE_TOKEN = 'token-de-sesion'

// SesionContext lo escucha para cerrar la sesión cuando la API rechaza el token.
export const EVENTO_SESION_VENCIDA = 'sesion-vencida'

export const leerToken = () => localStorage.getItem(CLAVE_TOKEN)
export const guardarToken = (token) => localStorage.setItem(CLAVE_TOKEN, token)
export const borrarToken = () => localStorage.removeItem(CLAVE_TOKEN)

async function pedir(ruta, { metodo = 'GET', json, formulario } = {}) {
  const token = leerToken()
  const cabeceras = {}
  if (token) cabeceras.Authorization = `Bearer ${token}`
  if (json) cabeceras['Content-Type'] = 'application/json'

  let respuesta
  try {
    respuesta = await fetch(`${API_URL}${ruta}`, {
      method: metodo,
      headers: cabeceras,
      body: json ? JSON.stringify(json) : formulario,
    })
  } catch {
    throw new Error('No se pudo conectar con la API. Revisa que esté levantada.')
  }

  const cuerpo = await respuesta.json().catch(() => null)
  if (respuesta.ok) return cuerpo

  if (respuesta.status === 401 && token) {
    borrarToken()
    window.dispatchEvent(new Event(EVENTO_SESION_VENCIDA))
  }
  // Los errores de las reglas traen un texto listo para mostrar; los de formato, una lista.
  const detalle = cuerpo?.detail
  throw new Error(typeof detalle === 'string' ? detalle : 'La API rechazó el pedido.')
}

// El encabezado y la pantalla de progreso escuchan este evento para actualizar el XP.
export const EVENTO_PROGRESO = 'musiq-progreso'
const avisarProgreso = (datos) => {
  window.dispatchEvent(new Event(EVENTO_PROGRESO))
  return datos
}

export const predecir = (texto, origen) =>
  pedir('/api/predict', { metodo: 'POST', json: { texto, origen } }).then(avisarProgreso)

export function predecirArchivo(archivo) {
  const formulario = new FormData()
  formulario.append('archivo', archivo)
  return pedir('/api/predict/batch', { metodo: 'POST', formulario })
}

export const responderEraEsta = (busquedaId, eraEsta) =>
  pedir(`/api/historial/${busquedaId}/respuesta`, {
    metodo: 'PUT',
    json: { era_esta: eraEsta },
  }).then(avisarProgreso)

export const verHistorial = ({ filtro = 'todas', limite = 20, desde = 0 } = {}) =>
  pedir(`/api/historial?${new URLSearchParams({ filtro, limite, desde })}`)

export const iniciarSesion = (correo, contrasena) =>
  pedir('/api/auth/login', { metodo: 'POST', json: { correo, contrasena } })

export const crearCuenta = (nombre, correo, contrasena) =>
  pedir('/api/auth/registro', { metodo: 'POST', json: { nombre, correo, contrasena } })

export const usuarioDeLaSesion = () => pedir('/api/auth/yo')

export const verMetricas = () => pedir('/api/metrics')

export const verCatalogo = () => pedir('/api/catalogo')

export const verEstado = () => pedir('/api/health')

// Proyecto final: el agente recibe la conversación completa ({ rol, texto }).
export const conversarConAgente = (mensajes) =>
  pedir('/api/agente', { metodo: 'POST', json: { mensajes } })

// Igual que conversarConAgente, pero recibe cada paso apenas ocurre (NDJSON): `alPaso` se
// llama con cada uno y la promesa termina con la respuesta completa.
export async function conversarConAgenteEnVivo(mensajes, alPaso) {
  const token = leerToken()
  let respuesta
  try {
    respuesta = await fetch(`${API_URL}/api/agente/en-vivo`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({ mensajes }),
    })
  } catch {
    throw new Error('No se pudo conectar con la API. Revisa que esté levantada.')
  }
  if (!respuesta.ok) {
    const detalle = (await respuesta.json().catch(() => null))?.detail
    throw new Error(typeof detalle === 'string' ? detalle : 'La API rechazó el pedido.')
  }

  const lector = respuesta.body.getReader()
  const decodificador = new TextDecoder()
  let pendiente = ''
  for (;;) {
    const { value, done } = await lector.read()
    pendiente += decodificador.decode(value ?? new Uint8Array(), { stream: !done })
    const lineas = pendiente.split('\n')
    pendiente = lineas.pop()
    for (const linea of lineas) {
      if (!linea.trim()) continue
      const evento = JSON.parse(linea)
      if (evento.evento === 'paso') alPaso(evento.paso)
      else if (evento.evento === 'fin') return evento.respuesta
      else if (evento.evento === 'error') throw new Error(evento.detalle)
    }
    if (done) throw new Error('El agente se cortó antes de responder. Intenta de nuevo.')
  }
}

// Modo reto, XP, racha, misiones y clasificación.
export const nuevoReto = () => pedir('/api/reto')

export const terminarReto = (aciertos, total) =>
  pedir('/api/retos', { metodo: 'POST', json: { aciertos, total } }).then(avisarProgreso)

export const verProgreso = () => pedir('/api/progreso')

export const verClasificacion = () => pedir('/api/clasificacion')
