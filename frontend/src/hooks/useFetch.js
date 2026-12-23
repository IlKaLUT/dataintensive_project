import { useCallback, useEffect, useState } from 'react'

export function useFetch(fetcher) {
  const [state, setState] = useState({ data: null, loading: true, error: null })
  const [tick, setTick] = useState(0)

  useEffect(() => {
    let alive = true
    fetcher().then(
      (data) => {
        if (alive) setState({ data, loading: false, error: null })
      },
      (err) => {
        if (alive) setState({ data: null, loading: false, error: err })
      },
    )
    return () => {
      alive = false
    }
  }, [fetcher, tick])

  const reload = useCallback(() => setTick((t) => t + 1), [])
  return { ...state, reload }
}
