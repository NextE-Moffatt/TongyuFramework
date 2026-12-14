import { apiClient, bearerConfig } from './client'

interface LoginCredentials {
  username: string
  password: string
}

interface LoginResponse {
  account_id: string
  username: string
  access_token: string
  token_type: 'bearer'
  expires_at: number
}

export async function login(credentials: LoginCredentials) {
  const { data } = await apiClient.post<LoginResponse>('/auth/login', credentials)
  return data
}

export async function logout(accessToken: string) {
  await apiClient.post('/auth/logout', undefined, bearerConfig(accessToken))
}
