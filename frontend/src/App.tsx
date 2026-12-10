import { useState, useEffect, createContext } from 'react'
import { Routes, Route } from 'react-router-dom'
import { ConfigProvider, theme } from 'antd'
import Layout from './components/Layout'
import Dashboard from './pages/Dashboard'
import Certificates from './pages/Certificates'
import DNSProviders from './pages/DNSProviders'
import Listeners from './pages/Listeners'

export const ThemeContext = createContext({
  dark: true,
  toggle: () => {},
})

function App() {
  const [dark, setDark] = useState(() => {
    const saved = localStorage.getItem('xcert-dark-mode')
    return saved !== null ? saved === 'true' : true
  })

  useEffect(() => {
    localStorage.setItem('xcert-dark-mode', String(dark))
    document.body.style.background = dark ? '#141414' : '#f5f5f5'
  }, [dark])

  const toggle = () => setDark((d) => !d)

  return (
    <ThemeContext.Provider value={{ dark, toggle }}>
      <ConfigProvider
        theme={{
          algorithm: dark ? theme.darkAlgorithm : theme.defaultAlgorithm,
          token: {
            colorPrimary: '#1677ff',
            borderRadius: 6,
          },
        }}
      >
        <Routes>
          <Route element={<Layout />}>
            <Route path="/" element={<Dashboard />} />
            <Route path="/certificates" element={<Certificates />} />
            <Route path="/dns-providers" element={<DNSProviders />} />
            <Route path="/listeners" element={<Listeners />} />
          </Route>
        </Routes>
      </ConfigProvider>
    </ThemeContext.Provider>
  )
}

export default App
