<template>
  <div class="auth-shell">
    <RouterView />
  </div>
</template>

<style scoped>
.auth-shell {
  min-height: 100vh;
  background:
    radial-gradient(ellipse at 20% 50%, rgba(30, 64, 175, 0.06), transparent 50%),
    radial-gradient(ellipse at 80% 20%, rgba(16, 185, 129, 0.05), transparent 40%),
    var(--bg);
}
</style>
