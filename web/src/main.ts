import { createApp } from "vue";
import { createPinia } from "pinia";
import App from "./App.vue";
import router from "./router";
import "./assets/theme.css";
import { useAuthStore } from "./stores/auth";

const app = createApp(App);
const pinia = createPinia();
app.use(pinia);
app.use(router);

const authStore = useAuthStore(pinia);

async function boot() {
  await Promise.all([authStore.initialize(), router.isReady()]);
  app.mount("#app");
}

boot().catch((err) => {
  console.error("[App] bootstrap failed:", err);
  app.mount("#app");
});
