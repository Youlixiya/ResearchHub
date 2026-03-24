<script setup lang="ts">
import { ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useAuthStore } from "../../stores/auth";
import { ArrowRight, Lock, Mail } from "lucide-vue-next";

const auth = useAuthStore();
const route = useRoute();
const router = useRouter();

const email = ref("");
const password = ref("");
const message = ref("");
const pending = ref(false);

async function doLogin() {
  pending.value = true;
  message.value = "";
  try {
    await auth.login(email.value, password.value);
    const redirect = typeof route.query.redirect === "string" ? route.query.redirect : "/literature";
    await router.push(redirect);
  } catch (err: any) {
    const detail = err?.response?.data?.detail;
    if (detail === "Invalid credentials") {
      message.value = "邮箱或密码不正确，请重试";
    } else if (err?.response?.status === 422) {
      message.value = "请输入有效的邮箱地址";
    } else if (err?.code === "ERR_NETWORK" || err?.message?.includes("Network")) {
      message.value = "网络连接失败，请检查后端服务是否启动";
    } else {
      message.value = detail || "登录失败，请稍后重试";
    }
  } finally {
    pending.value = false;
  }
}
</script>

<template>
  <section class="auth-page">
    <div class="auth-layout">
      <aside class="auth-hero">
        <div class="auth-hero-inner">
          <div class="auth-logo">
            <img src="/rh-logo.svg" alt="" class="auth-logo-img" width="28" height="28" />
          </div>
          <h1 class="auth-hero-title">欢迎回来</h1>
          <p class="auth-hero-desc">
            登录后继续使用文献管理、科研助手、论文写作与智能审稿完整工作流。
          </p>
          <ul class="auth-features">
            <li>
              <span class="feature-dot"></span>
              项目级文献沉淀与追踪
            </li>
            <li>
              <span class="feature-dot"></span>
              AI 辅助生成研究思路
            </li>
            <li>
              <span class="feature-dot"></span>
              统一科研任务管理入口
            </li>
          </ul>
        </div>
      </aside>

      <div class="auth-form-side">
        <div class="auth-form-wrap">
          <header class="auth-form-head">
            <h2 class="auth-form-title">账号登录</h2>
            <p class="page-subtitle">使用你的邮箱和密码进入工作台</p>
          </header>

          <div class="field">
            <label for="login-email">邮箱</label>
            <div class="input-wrap">
              <Mail :size="16" class="input-icon" />
              <input
                id="login-email"
                v-model="email"
                class="input input-with-icon"
                placeholder="name@lab.edu"
                autocomplete="email"
              />
            </div>
          </div>
          <div class="field">
            <label for="login-password">密码</label>
            <div class="input-wrap">
              <Lock :size="16" class="input-icon" />
              <input
                id="login-password"
                v-model="password"
                class="input input-with-icon"
                type="password"
                placeholder="请输入密码"
                autocomplete="current-password"
                @keydown.enter="doLogin"
              />
            </div>
          </div>

          <button class="btn btn-primary btn-lg login-submit" :disabled="pending" @click="doLogin">
            {{ pending ? "登录中..." : "登录" }}
            <ArrowRight v-if="!pending" :size="16" />
          </button>

          <p v-if="message" class="status status-error" style="text-align: center;">{{ message }}</p>

          <div class="auth-switch">
            <span>还没有账号？</span>
            <RouterLink
              class="auth-switch-link"
              :to="`/auth/register${route.query.redirect ? `?redirect=${route.query.redirect}` : ''}`"
            >
              立即注册
            </RouterLink>
          </div>
        </div>
      </div>
    </div>
  </section>
</template>

<style scoped>
.auth-layout {
  width: 100%;
  max-width: 960px;
  display: grid;
  grid-template-columns: 1fr 1fr;
  border-radius: var(--radius-xl);
  overflow: hidden;
  background: var(--surface);
  box-shadow: var(--shadow-xl);
  border: 1px solid var(--surface-border);
}

.auth-hero {
  background:
    radial-gradient(ellipse at 30% 20%, rgba(30, 64, 175, 0.12), transparent 60%),
    radial-gradient(ellipse at 80% 80%, rgba(16, 185, 129, 0.08), transparent 50%),
    linear-gradient(135deg, #0F172A, #1E293B);
  padding: 48px 40px;
  display: flex;
  align-items: center;
}

.auth-hero-inner {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.auth-logo {
  width: 44px;
  height: 44px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 12px;
  background: #fff;
  border: 1px solid rgba(248, 250, 252, 0.12);
  box-shadow: 0 4px 14px rgba(15, 23, 42, 0.2);
}

.auth-logo-img {
  display: block;
  width: 28px;
  height: 28px;
  object-fit: contain;
}

.auth-hero-title {
  margin: 0;
  font-size: 1.75rem;
  font-weight: 800;
  color: #F8FAFC;
  letter-spacing: -0.02em;
}

.auth-hero-desc {
  margin: 0;
  font-size: 0.875rem;
  line-height: 1.7;
  color: #94A3B8;
}

.auth-features {
  list-style: none;
  margin: 8px 0 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.auth-features li {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 0.8125rem;
  color: #CBD5E1;
}

.feature-dot {
  width: 6px;
  height: 6px;
  border-radius: 999px;
  background: #3B82F6;
  flex-shrink: 0;
}

/* ─── Form Side ─── */

.auth-form-side {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 48px 40px;
}

.auth-form-wrap {
  width: 100%;
  max-width: 360px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.auth-form-head {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-bottom: 8px;
}

.auth-form-title {
  margin: 0;
  font-size: 1.375rem;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.input-wrap {
  position: relative;
}

.input-icon {
  position: absolute;
  left: 12px;
  top: 50%;
  transform: translateY(-50%);
  color: var(--text-tertiary);
  pointer-events: none;
}

.input-with-icon {
  padding-left: 38px;
}

.login-submit {
  width: 100%;
  margin-top: 4px;
}

.auth-switch {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  font-size: 0.8125rem;
  color: var(--text-tertiary);
}

.auth-switch-link {
  font-weight: 700;
  color: var(--primary);
}

.auth-switch-link:hover {
  color: var(--primary-hover);
}

@media (max-width: 768px) {
  .auth-layout {
    grid-template-columns: 1fr;
    max-width: 480px;
  }

  .auth-hero {
    padding: 32px 28px;
  }

  .auth-form-side {
    padding: 32px 28px;
  }
}
</style>
