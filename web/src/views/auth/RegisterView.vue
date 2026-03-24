<script setup lang="ts">
import { ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useAuthStore } from "../../stores/auth";
import { ArrowRight, Lock, Mail, UserPlus } from "lucide-vue-next";

const auth = useAuthStore();
const route = useRoute();
const router = useRouter();

const username = ref("");
const email = ref("");
const password = ref("");
const message = ref("");
const messageType = ref<"error" | "">("");
const pending = ref(false);

function validate(): string | null {
  const name = username.value.trim();
  const mail = email.value.trim();
  const pass = password.value;
  if (!name) return "请输入用户名";
  if (name.length > 255) return "用户名不能超过 255 个字符";
  if (!mail) return "请输入邮箱地址";
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(mail)) return "请输入有效的邮箱地址";
  if (!pass) return "请输入密码";
  if (pass.length < 8) return "密码至少需要 8 位字符";
  return null;
}

function parseError(err: any): string {
  const status = err?.response?.status;
  const data = err?.response?.data;

  if (err?.code === "ERR_NETWORK" || err?.message?.includes("Network")) {
    return "网络连接失败，请检查后端服务是否启动";
  }

  if (status === 409) {
    return "该邮箱已被注册，请直接登录或使用其他邮箱";
  }

  if (status === 422 && data?.detail) {
    const details = data.detail;
    if (Array.isArray(details)) {
      const msgs: string[] = [];
      for (const d of details) {
        const field = d.loc?.[d.loc.length - 1];
        const msg = d.msg || "";
        if (field === "email") {
          msgs.push("邮箱格式不正确");
        } else if (field === "password") {
          if (msg.includes("at least") || msg.includes("min_length")) {
            msgs.push("密码至少需要 8 位字符");
          } else {
            msgs.push("密码格式不正确");
          }
        } else if (field === "username" || msg.includes("username")) {
          msgs.push("请输入用户名");
        } else {
          msgs.push(msg);
        }
      }
      return msgs.join("；") || "请检查输入信息";
    }
    if (typeof details === "string") return details;
  }

  return data?.detail || "注册失败，请稍后重试";
}

async function doRegister() {
  const validationError = validate();
  if (validationError) {
    message.value = validationError;
    messageType.value = "error";
    return;
  }
  pending.value = true;
  message.value = "";
  messageType.value = "";
  try {
    await auth.register(email.value.trim(), password.value, username.value.trim());
    const redirect = typeof route.query.redirect === "string" ? route.query.redirect : "/literature";
    await router.push(redirect);
  } catch (err: any) {
    message.value = parseError(err);
    messageType.value = "error";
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
          <h1 class="auth-hero-title">加入 ResearchHub</h1>
          <p class="auth-hero-desc">
            注册后即可开启文献管理、写作、绘图和智能审稿全流程科研工具。
          </p>
          <ul class="auth-features">
            <li>
              <span class="feature-dot"></span>
              一键导入 arXiv、顶会论文
            </li>
            <li>
              <span class="feature-dot"></span>
              RAG 驱动的科研助手
            </li>
            <li>
              <span class="feature-dot"></span>
              团队协作与项目管理
            </li>
          </ul>
        </div>
      </aside>

      <div class="auth-form-side">
        <div class="auth-form-wrap">
          <header class="auth-form-head">
            <h2 class="auth-form-title">创建账户</h2>
            <p class="page-subtitle">填写基本信息即可开始使用</p>
          </header>

          <div class="field">
            <label for="register-name">用户名</label>
            <div class="input-wrap">
              <UserPlus :size="16" class="input-icon" />
              <input
                id="register-name"
                v-model="username"
                class="input input-with-icon"
                placeholder="请输入用户名"
                autocomplete="username"
              />
            </div>
          </div>
          <div class="field">
            <label for="register-email">邮箱</label>
            <div class="input-wrap">
              <Mail :size="16" class="input-icon" />
              <input
                id="register-email"
                v-model="email"
                class="input input-with-icon"
                placeholder="name@lab.edu"
                autocomplete="email"
              />
            </div>
          </div>
          <div class="field">
            <label for="register-password">密码</label>
            <div class="input-wrap">
              <Lock :size="16" class="input-icon" />
              <input
                id="register-password"
                v-model="password"
                class="input input-with-icon"
                type="password"
                placeholder="至少 8 位字符"
                autocomplete="new-password"
                @keydown.enter="doRegister"
              />
            </div>
            <span class="field-hint">密码长度至少 8 位，建议包含字母和数字</span>
          </div>

          <button class="btn btn-primary btn-lg register-submit" :disabled="pending" @click="doRegister">
            {{ pending ? "注册中..." : "注册并登录" }}
            <ArrowRight v-if="!pending" :size="16" />
          </button>

          <p v-if="message" class="status" :class="{ 'status-error': messageType === 'error' }" style="text-align: center;">{{ message }}</p>

          <div class="auth-switch">
            <span>已有账号？</span>
            <RouterLink
              class="auth-switch-link"
              :to="`/auth/login${route.query.redirect ? `?redirect=${route.query.redirect}` : ''}`"
            >
              去登录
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

.register-submit {
  width: 100%;
  margin-top: 4px;
}

.field-hint {
  display: block;
  margin-top: 4px;
  font-size: 0.6875rem;
  color: var(--text-tertiary);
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
