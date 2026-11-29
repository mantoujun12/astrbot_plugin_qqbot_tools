import { createApp } from 'vue'
import App from './App.vue'
import { router } from './router'
import { vuetify } from './plugins/vuetify'
// The scss entry compiles Vuetify's styles together with the ported AstrBot
// Dashboard style set and registers the bundled Outfit font (scss/_fonts.scss);
// it must be the single source of component styles.
import './scss/style.scss'

createApp(App).use(router).use(vuetify).mount('#app')
