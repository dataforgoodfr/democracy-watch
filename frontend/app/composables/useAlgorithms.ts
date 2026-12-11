import type { Algorithms } from '~/types/projection'

export function useAlgorithms() {
  const api = useApi()
  return useAsyncData('projection-algorithms', () =>
    api<Algorithms>('/projections/algorithms')
  )
}
