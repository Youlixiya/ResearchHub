<script setup lang="ts">
import { ref } from "vue";
import type { CreateInstanceParams } from "../../api/modules/code-dev";
import { createInstance } from "../../api/modules/code-dev";
import { Plus, X } from "lucide-vue-next";

const emit = defineEmits<{ close: []; created: [uuid: string] }>();

const GPU_OPTIONS = [
  { label: "H800-80G 通用型", value: "h800" },
  { label: "PRO6000-96G 性能型", value: "pro6000-p" },
  { label: "4090-48G 通用型", value: "v-48g" },
  { label: "4080(S)-32G 性能型", value: "v-32g-p" },
  { label: "3090-48G 通用型", value: "v-48g-350w" },
  { label: "5090-32G 性能型", value: "5090-p" },
];

const DC_OPTIONS = [
  { label: "系统自动选择", value: "" },
  { label: "西北区", value: "westDC3" },
  { label: "北京区", value: "beijingDC2" },
];

const form = ref({
  gpu_spec_uuid: "pro6000-p",
  image_uuid: "",
  req_gpu_amount: 1,
  cuda_v_from: 118,
  expand_system_disk_by_gb: 0,
  data_center: "",
  instance_name: "",
});

const loading = ref(false);
const error = ref("");

async function handleCreate() {
  if (!form.value.image_uuid.trim()) {
    error.value = "请输入镜像 UUID";
    return;
  }
  loading.value = true;
  error.value = "";
  try {
    const params: CreateInstanceParams = {
      gpu_spec_uuid: form.value.gpu_spec_uuid,
      image_uuid: form.value.image_uuid.trim(),
      req_gpu_amount: form.value.req_gpu_amount,
      cuda_v_from: form.value.cuda_v_from,
      expand_system_disk_by_gb: form.value.expand_system_disk_by_gb,
      instance_name: form.value.instance_name,
    };
    if (form.value.data_center) {
      params.data_center_list = [form.value.data_center];
    }
    const result = await createInstance(params);
    emit("created", result.instance_uuid);
  } catch (e: any) {
    error.value = e.response?.data?.detail || "创建失败";
  } finally {
    loading.value = false;
  }
}
</script>

<template>
  <div class="overlay" @click.self="emit('close')">
    <div class="modal" style="width: 560px;">
      <div class="modal-header">
        <div style="display: flex; align-items: center; gap: 8px;">
          <Plus :size="18" style="color: var(--accent);" />
          <h3 style="margin: 0; font-size: 1rem;">创建 AutoDL 实例</h3>
        </div>
        <button class="btn btn-ghost btn-icon" @click="emit('close')">
          <X :size="16" />
        </button>
      </div>
      <div class="modal-body" style="display: grid; gap: 16px;">
        <div class="grid-2">
          <div class="field">
            <label>GPU 型号</label>
            <select v-model="form.gpu_spec_uuid" class="select">
              <option v-for="g in GPU_OPTIONS" :key="g.value" :value="g.value">{{ g.label }}</option>
            </select>
          </div>
          <div class="field">
            <label>GPU 数量</label>
            <select v-model.number="form.req_gpu_amount" class="select">
              <option :value="1">1</option>
              <option :value="2">2</option>
              <option :value="3">3</option>
              <option :value="4">4</option>
            </select>
          </div>
        </div>

        <div class="field">
          <label>镜像 UUID <span style="color: var(--danger);">*</span></label>
          <input v-model="form.image_uuid" class="input" placeholder="image-xxxxxxxxx（在私有镜像列表查看）" />
        </div>

        <div class="grid-2">
          <div class="field">
            <label>数据中心</label>
            <select v-model="form.data_center" class="select">
              <option v-for="dc in DC_OPTIONS" :key="dc.value" :value="dc.value">{{ dc.label }}</option>
            </select>
          </div>
          <div class="field">
            <label>最低 CUDA 版本</label>
            <input v-model.number="form.cuda_v_from" class="input" type="number" placeholder="118" />
          </div>
        </div>

        <div class="grid-2">
          <div class="field">
            <label>系统盘扩容 (GB)</label>
            <input v-model.number="form.expand_system_disk_by_gb" class="input" type="number" min="0" max="500" />
          </div>
          <div class="field">
            <label>实例名称</label>
            <input v-model="form.instance_name" class="input" placeholder="可选" />
          </div>
        </div>

        <p v-if="error" class="status status-error">{{ error }}</p>
      </div>
      <div class="modal-footer">
        <button class="btn btn-secondary" @click="emit('close')">取消</button>
        <button class="btn btn-accent" :disabled="loading" @click="handleCreate">
          {{ loading ? '创建中...' : '创建实例' }}
        </button>
      </div>
    </div>
  </div>
</template>
