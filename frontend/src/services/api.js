import axios from 'axios'

const apiBaseUrl = (import.meta.env.VITE_API_URL || '').replace(/\/+$/, '')

const api = axios.create({
  baseURL: apiBaseUrl,
  timeout: 10000,
  withCredentials: true,
  headers: {
    'Content-Type': 'application/json',
  },
})

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.code === 'ECONNABORTED') {
      return Promise.reject(new Error('The server request timed out.'))
    }
    const apiError = error.response?.data?.error
    if (apiError) {
      const message = typeof apiError === 'string' ? apiError : apiError.message
      return Promise.reject(new Error(message || 'The request could not be completed.'))
    }
    if (!error.response) {
      return Promise.reject(new Error('Unable to connect to the SmartRoute API.'))
    }
    return Promise.reject(error)
  },
)

export default api
