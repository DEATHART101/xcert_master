import { Routes, Route } from 'react-router-dom'
import Layout from './components/Layout'
import Dashboard from './pages/Dashboard'
import Certificates from './pages/Certificates'
import DNSProviders from './pages/DNSProviders'
import Listeners from './pages/Listeners'

function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<Dashboard />} />
        <Route path="/certificates" element={<Certificates />} />
        <Route path="/dns-providers" element={<DNSProviders />} />
        <Route path="/listeners" element={<Listeners />} />
      </Route>
    </Routes>
  )
}

export default App
