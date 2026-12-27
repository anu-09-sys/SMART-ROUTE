import { useCallback, useEffect, useRef, useState } from 'react'

export function useApi(request, dependencies = []) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const requestRef = useRef(request)
  requestRef.current = request

  const execute = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const response = await requestRef.current()
      setData(response.data)
      return response.data
    } catch (requestError) {
      setError(requestError)
      return null
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    execute()
  }, [...dependencies, execute])

  return { data, loading, error, execute }
}
