// Sonidos propios del modo reto, generados con Web Audio: no hace falta ningún archivo.

const CLAVE_SILENCIO = 'musiq.reto.silencio'
let contexto = null

export const estaSilenciado = () => localStorage.getItem(CLAVE_SILENCIO) === '1'
export const cambiarSilencio = (silencio) =>
  localStorage.setItem(CLAVE_SILENCIO, silencio ? '1' : '0')

function tono(frecuencia, inicio, duracion, tipo = 'sine', volumen = 0.18) {
  const osc = contexto.createOscillator()
  const ganancia = contexto.createGain()
  osc.type = tipo
  osc.frequency.value = frecuencia
  const t = contexto.currentTime + inicio
  ganancia.gain.setValueAtTime(0.0001, t)
  ganancia.gain.exponentialRampToValueAtTime(volumen, t + 0.02)
  ganancia.gain.exponentialRampToValueAtTime(0.0001, t + duracion)
  osc.connect(ganancia).connect(contexto.destination)
  osc.start(t)
  osc.stop(t + duracion + 0.05)
}

function sonar(notas) {
  if (estaSilenciado()) return
  try {
    contexto ??= new AudioContext()
    notas.forEach((n) => tono(...n))
  } catch {
    // Sin audio disponible, el juego sigue en silencio.
  }
}

// Do y Sol: dos notas que suben.
export const sonidoAcierto = () =>
  sonar([
    [523.25, 0, 0.14],
    [783.99, 0.1, 0.22],
  ])

// Dos notas graves que bajan.
export const sonidoError = () =>
  sonar([
    [220, 0, 0.18, 'triangle'],
    [174.61, 0.14, 0.26, 'triangle'],
  ])

// Arpegio de Do mayor al terminar.
export const sonidoFinal = () =>
  sonar([
    [523.25, 0, 0.15],
    [659.25, 0.12, 0.15],
    [783.99, 0.24, 0.15],
    [1046.5, 0.36, 0.35],
  ])
