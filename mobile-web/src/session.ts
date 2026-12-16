import type { ComputedRef, InjectionKey, ShallowRef } from 'vue'
import type { ExpertSelection } from './api/agents'

export const accessTokenKey: InjectionKey<ComputedRef<string | undefined>> = Symbol('accessToken')
export const accountIdKey: InjectionKey<ComputedRef<string | undefined>> = Symbol('accountId')
export const chatExpertKey: InjectionKey<ShallowRef<ExpertSelection | undefined>> = Symbol('chatExpert')
