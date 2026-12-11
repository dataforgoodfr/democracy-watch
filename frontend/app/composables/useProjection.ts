import type { Projection } from '~/types/projection'

export function useProjection(textUid: Ref<string>, algorithm: Ref<string>) {
  const api = useApi()
  return useAsyncData(
    () => `projection-${textUid.value}-${algorithm.value}`,
    () =>
      api<Projection>('/projections', {
        query: { text_uid: textUid.value, algorithm: algorithm.value }
      }),
    { watch: [textUid, algorithm] }
  )
}
