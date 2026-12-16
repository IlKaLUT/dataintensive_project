import { useState, useEffect } from 'react'

function App() {
  const [status, setStatus] = useState('Checking...')
  useEffect(() => {
    fetch('/api/test').then((res) => setStatus(res.text())).catch((err) => setStatus(err.message))}, []);
  return <p>{status}</p>;
}

export default App
