import { useEffect } from 'react'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'

import BarraUltimaCancion from './components/BarraUltimaCancion.jsx'
import Encabezado from './components/Encabezado.jsx'
import Analizar from './pages/Analizar.jsx'
import Agente from './pages/Agente.jsx'
import Archivo from './pages/Archivo.jsx'
import Buscar from './pages/Buscar.jsx'
import Historial from './pages/Historial.jsx'
import Ingreso from './pages/Ingreso.jsx'
import Metricas from './pages/Metricas.jsx'
import Progreso from './pages/Progreso.jsx'
import Resultado from './pages/Resultado.jsx'
import Reto from './pages/Reto.jsx'

export default function App() {
  const { pathname } = useLocation()

  useEffect(() => {
    window.scrollTo(0, 0)
  }, [pathname])

  return (
    <>
      <Encabezado />
      <div className="panel">
        <main className="contenido">
          <Routes>
            <Route path="/" element={<Buscar />} />
            <Route path="/resultado" element={<Resultado />} />
            <Route path="/analizar" element={<Analizar />} />
            <Route path="/agente" element={<Agente />} />
            <Route path="/archivo" element={<Archivo />} />
            <Route path="/historial" element={<Historial />} />
            <Route path="/reto" element={<Reto />} />
            <Route path="/progreso" element={<Progreso />} />
            <Route path="/metricas" element={<Metricas />} />
            <Route path="/ingreso" element={<Ingreso />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
      </div>
      <BarraUltimaCancion />
    </>
  )
}
