// Lo que recibe la pantalla de resultado en location.state. Va en el historial del
// navegador para que sobreviva a recargar la página y a volver atrás.

export const estadoDeBusqueda = (texto, origen, resultado, usuario) => ({
  texto,
  origen,
  resultado,
  busquedaId: resultado.busqueda_id,
  usuarioId: usuario?.id ?? null,
  respuesta: null,
})

// Una fila de /api/historial no trae `pasos` ni `confianza_baja`.
export const estadoDesdeHistorial = (fila, usuario) => ({
  texto: fila.fragmento,
  origen: fila.origen,
  resultado: fila,
  busquedaId: fila.id,
  usuarioId: usuario.id,
  respuesta: fila.respuesta,
})

export const porcentaje = (probabilidad) => `${Math.round(probabilidad * 100)} %`

export const anchoDeBarra = (probabilidad) => `${Math.round(probabilidad * 100)}%`

// Última canción que vio el usuario, para la barra de abajo. Se guarda en el navegador.
const CLAVE_ULTIMA = 'musiq.ultima-cancion'
export const EVENTO_ULTIMA = 'musiq-ultima-cancion'

export function guardarUltimaCancion(busqueda) {
  try {
    localStorage.setItem(CLAVE_ULTIMA, JSON.stringify(busqueda))
    window.dispatchEvent(new Event(EVENTO_ULTIMA))
  } catch {
    // Sin almacenamiento disponible, la barra simplemente no aparece.
  }
}

export function leerUltimaCancion() {
  try {
    const guardada = JSON.parse(localStorage.getItem(CLAVE_ULTIMA))
    return guardada?.resultado?.titulo ? guardada : null
  } catch {
    return null
  }
}

export function olvidarUltimaCancion() {
  localStorage.removeItem(CLAVE_ULTIMA)
  window.dispatchEvent(new Event(EVENTO_ULTIMA))
}
