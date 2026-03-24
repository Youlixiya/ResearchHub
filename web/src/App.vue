<template>
  <!-- 单一根 outlet：避免登录/主站两个 RouterView 用 v-if 切换时 outlet 与当前 URL 偶发不同步 -->
  <RouterView />
</template>
