import { createApp } from 'vue'
import App from './App.vue'
import { router } from './router'
import { vuetify } from './plugins/vuetify'
// Bundled Outfit variable font (Latin subset only; CJK falls back to system
// fonts). The registered family is 'Outfit Variable', referenced by
// $body-font-family in scss/_variables.scss.
import '@fontsource-variable/outfit'
// The scss entry compiles Vuetify's styles together with the ported AstrBot
// Dashboard style set; it must be the single source of component styles.
import './scss/style.scss'

createApp(App).use(router).use(vuetify).mount('#app')
