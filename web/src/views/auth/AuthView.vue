<script setup lang="ts">
import { ref } from "vue";
import { useRouter } from "vue-router";
import { useAuthStore } from "../../stores/auth";

const auth = useAuthStore();
const router = useRouter();
const mode = ref<"login" | "register">("login");
const username = ref("");
const email = ref("");
const password = ref("");
const message = ref("");
const pending = ref(false);

async function submitAuth() {
  pending.value = true;
  message.value = "";
  try {
    if (mode.value === "login") {
      await auth.login(email.value, password.value);
      message.value = "登录成功，正在进入工作台...";
    } else {
      await auth.register(email.value, password.value, username.value);
      message.value = "注册并登录成功，正在进入工作台...";
    }
    await router.push("/literature");
  } catch (error) {
    message.value = mode.value === "login" ? "登录失败，请检查账号密码" : "注册失败，请检查输入信息";
  } finally {
    pending.value = false;
  }
}
</script>

<template>
  <section class="page">
    <header class="page-head">
      <h1 class="page-title">账户登录</h1>
      <p class="page-subtitle">登录后可使用文献库、科研助手和审稿等完整功能。</p>
    </header>

    <div class="panel" style="max-width: 520px;">
      <div class="btn-row">
        <button class="btn" :class="mode === 'login' ? 'btn-primary' : 'btn-secondary'" @click="mode = 'login'">
          登录
        </button>
        <button class="btn" :class="mode === 'register' ? 'btn-primary' : 'btn-secondary'" @click="mode = 'register'">
          注册
        </button>
      </div>
      <div v-if="mode === 'register'" class="field">
        <label for="auth-full-name">用户名</label>
        <input id="auth-full-name" v-model="username" class="input" placeholder="请输入你的用户名" autocomplete="username" />
      </div>
      <div class="field">
        <label for="auth-email">邮箱</label>
        <input id="auth-email" v-model="email" class="input" placeholder="name@lab.edu" autocomplete="email" />
      </div>
      <div class="field">
        <label for="auth-password">密码</label>
        <input id="auth-password" v-model="password" class="input" type="password" placeholder="请输入密码" autocomplete="current-password" />
      </div>
      <div class="btn-row">
        <button class="btn btn-primary" :disabled="pending" @click="submitAuth">
          {{ pending ? "提交中..." : mode === "login" ? "登录" : "注册并登录" }}
        </button>
      </div>
      <p v-if="message" class="status">{{ message }}</p>
    </div>
  </section>
</template>
