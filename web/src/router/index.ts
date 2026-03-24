import { createRouter, createWebHistory } from "vue-router";

const routes = [
  {
    path: "/auth",
    component: () => import("../layouts/AuthLayout.vue"),
    children: [
      { path: "", redirect: "login" },
      { path: "login", component: () => import("../views/auth/LoginView.vue") },
      { path: "register", component: () => import("../views/auth/RegisterView.vue") },
    ],
  },
  {
    path: "/",
    component: () => import("../layouts/MainLayout.vue"),
    children: [
      { path: "", component: () => import("../views/HomeView.vue") },
      {
        path: "literature",
        component: () => import("../views/literature/LiteratureView.vue"),
        meta: { requiresAuth: true },
      },
      {
        path: "assistant",
        component: () => import("../views/assistant/AssistantView.vue"),
        meta: { requiresAuth: true },
      },
      {
        path: "code-dev",
        component: () => import("../views/code-dev/CodeDevView.vue"),
        meta: { requiresAuth: true },
      },
      {
        path: "paper",
        component: () => import("../views/paper/PaperView.vue"),
        meta: { requiresAuth: true },
      },
      {
        path: "plotting",
        component: () => import("../views/plotting/PlottingView.vue"),
        meta: { requiresAuth: true },
      },
      {
        path: "review",
        component: () => import("../views/review/ReviewView.vue"),
        meta: { requiresAuth: true },
      },
    ],
  },
];

const router = createRouter({
  history: createWebHistory(),
  routes,
});

router.beforeEach((to) => {
  const isAuthPage = to.path.startsWith("/auth");
  const token = localStorage.getItem("access_token");
  const requiresAuth = to.matched.some((record) => record.meta.requiresAuth === true);

  if (isAuthPage && token) {
    return typeof to.query.redirect === "string" ? to.query.redirect : "/";
  }

  if (!requiresAuth) {
    return true;
  }

  if (!token) {
    return `/auth/login?redirect=${encodeURIComponent(to.fullPath)}`;
  }

  return true;
});

router.onError((error) => {
  console.warn("[Router] Navigation error:", error);
});

export default router;
