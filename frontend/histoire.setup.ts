import { defineSetupVue3 } from '@histoire/plugin-vue'
import histoireStyles from '@/assets/css/histoire.css?inline'
import GlobalWrapper from '@/components/histoire/GlobalWrapper.vue'

export const setupVue3 = defineSetupVue3(({ addWrapper }) => {
  addWrapper(GlobalWrapper)

  if (document.getElementById('histoire-native-background')) return

  const style = document.createElement('style')
  style.id = 'histoire-native-background'
  style.textContent = histoireStyles
  document.head.append(style)
})
