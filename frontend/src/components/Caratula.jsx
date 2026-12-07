// Carátula generada: el catálogo no tiene portadas, así que cada canción recibe un degradado
// propio calculado a partir del título y el artista, con las iniciales del título. La misma
// canción siempre se ve igual en todas las pantallas.

function numeroDe(texto) {
  let hash = 0
  for (const letra of texto) hash = (hash * 31 + letra.codePointAt(0)) >>> 0
  return hash
}

function iniciales(titulo) {
  const palabras = titulo
    .replace(/[^\p{L}\p{N}\s]/gu, '')
    .split(/\s+/)
    .filter(Boolean)
  const elegidas = palabras.length > 1 ? [palabras[0], palabras.at(-1)] : palabras
  return elegidas.map((p) => p[0].toUpperCase()).join('') || '♪'
}

export function coloresDe(titulo = '', artista = '') {
  const hash = numeroDe(`${titulo}|${artista}`)
  const tono = hash % 360
  const giro = 30 + (hash % 50)
  return [`hsl(${tono} 70% 52%)`, `hsl(${(tono + giro) % 360} 65% 28%)`]
}

export default function Caratula({ titulo = '', artista = '', tamano = 'grande' }) {
  const [claro, oscuro] = coloresDe(titulo, artista)
  return (
    <span
      className={`caratula caratula-${tamano}`}
      style={{ background: `linear-gradient(135deg, ${claro}, ${oscuro})` }}
      aria-hidden="true"
    >
      <span className="caratula-letras">{iniciales(titulo)}</span>
    </span>
  )
}
