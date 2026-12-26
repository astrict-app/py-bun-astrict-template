import { createApp } from 'vue'
import App from './App.vue'
import { reportErrors } from './lib/errors'
import './style.css'

const app = createApp(App)
reportErrors(app)
app.mount('#app')
