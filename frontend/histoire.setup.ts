import histoireStyles from '@/assets/css/histoire.css?inline'

export function setupVue3() {
  if (document.getElementById('histoire-native-background')) return

  const style = document.createElement('style')
  style.id = 'histoire-native-background'
  style.textContent = histoireStyles
  document.head.append(style)
}
