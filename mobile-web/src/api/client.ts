import axios from 'axios'

export const apiClient = axios.create({
  baseURL: '/api',
  timeout: 10_000,
})

export function bearerConfig(accessToken: string) {
  return { headers: { Authorization: `Bearer ${accessToken}` } }
}
