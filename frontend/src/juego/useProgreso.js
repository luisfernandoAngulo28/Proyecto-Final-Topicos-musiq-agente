import { useEffect, useState } from 'react'

import { EVENTO_PROGRESO, verProgreso } from '../api/cliente.js'
import { useSesion } from '../sesion/SesionContext.jsx'

// XP, racha y misiones del usuario. Se vuelve a pedir cada vez que algo suma XP.
export function useProgreso() {
  const { usuario } = useSesion()
  const [progreso, setProgreso] = useState(null)

  useEffect(() => {
    if (!usuario) {
      setProgreso(null)
      return undefined
    }
    let vigente = true
    const cargar = () =>
      verProgreso()
        .then((datos) => vigente && setProgreso(datos))
        .catch(() => {})
    cargar()
    window.addEventListener(EVENTO_PROGRESO, cargar)
    return () => {
      vigente = false
      window.removeEventListener(EVENTO_PROGRESO, cargar)
    }
  }, [usuario])

  return progreso
}
