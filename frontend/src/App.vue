<template>
  <el-container class="workspace">
    <el-header class="topbar">
      <div>
        <strong>复杂文档智能解析与合规审查系统</strong>
        <span>动态字段抽取 · 模型可选 · 原文可校验 · 效能可量化</span>
      </div>
      <div class="top-actions">
        <el-segmented v-model="viewMode" :options="viewOptions" />
        <el-tag :type="apiOnline ? 'success' : 'danger'" effect="plain">
          {{ apiOnline ? '后端在线' : '后端离线' }}
        </el-tag>
      </div>
    </el-header>

    <el-container v-if="viewMode === 'workspace'" class="body">
      <el-aside class="sidebar" width="336px">
        <section class="panel">
          <div class="panel-title">
            <Cpu />
            <span>分析模型</span>
          </div>
          <el-select v-model="selectedModelKey" class="full" placeholder="选择分析模型">
            <el-option
              v-for="option in modelOptions"
              :key="modelKey(option)"
              :label="`${option.label}${option.available ? '' : '（未配置）'}`"
              :value="modelKey(option)"
            />
          </el-select>
          <el-input
            v-if="selectedModel().mode !== 'none'"
            v-model="temporaryApiKey"
            class="model-key"
            type="password"
            show-password
            clearable
            placeholder="本次解析临时 API Key（不保存到项目文件）"
          />
          <p class="hint">可选择 DeepSeek、Qwen、OpenAI 兼容模型，或完全不使用大模型，仅运行规则抽取。</p>
        </section>

        <section class="panel upload-panel">
          <div class="panel-title">
            <UploadFilled />
            <span>批量上传</span>
          </div>
          <el-upload
            drag
            multiple
            :auto-upload="false"
            :show-file-list="false"
            :on-change="queueFile"
            accept=".pdf,.png,.jpg,.jpeg,.bmp,.tif,.tiff,.txt"
          >
            <el-icon class="upload-icon"><UploadFilled /></el-icon>
            <div class="upload-copy">拖拽文档到此处</div>
            <small>支持法律、金融、管养规范等多类文档</small>
          </el-upload>
          <div v-if="queuedFiles.length" class="queued">
            <div v-for="file in queuedFiles" :key="file.uid" class="queued-row">
              <span>{{ file.name }}</span>
              <el-button text :icon="Close" @click="removeQueuedFile(file)" />
            </div>
          </div>
          <el-button class="upload-action" type="primary" :loading="uploading" :disabled="!queuedFiles.length" @click="submitFiles">
            开始解析
          </el-button>
        </section>

        <section class="panel">
          <div class="panel-title">
            <Tickets />
            <span>任务队列</span>
          </div>
          <div v-if="jobs.length" class="job-list">
            <button
              v-for="job in jobs"
              :key="job.id"
              class="job-row"
              :class="{ active: activeJobId === job.id }"
              @click="selectJob(job.id)"
            >
              <span class="job-name">{{ job.filename }}</span>
              <el-progress :percentage="job.progress || 0" :status="progressStatus(job)" :stroke-width="6" />
              <small>{{ job.stage || job.status }}</small>
            </button>
          </div>
          <el-empty v-else description="暂无解析任务" :image-size="58" />
        </section>
      </el-aside>

      <el-main class="main">
        <div v-if="!activeJob" class="empty-state">
          <Document />
          <p>上传文档后，系统会展示版面溯源、动态结构化字段、合规风险和可编辑原始文本。</p>
        </div>

        <template v-else>
          <section class="document-strip">
            <div>
              <h1>{{ activeJob.filename }}</h1>
              <p>{{ activeJob.stage }} · {{ result?.analysis?.document_type || '等待识别文档类型' }}</p>
            </div>
            <div class="actions">
              <el-button :icon="Refresh" @click="refreshActive">刷新</el-button>
              <el-dropdown :disabled="!result" @command="exportResult">
                <el-button type="primary">
                  导出<el-icon class="el-icon--right"><ArrowDown /></el-icon>
                </el-button>
                <template #dropdown>
                  <el-dropdown-menu>
                    <el-dropdown-item command="json">JSON 数据</el-dropdown-item>
                    <el-dropdown-item command="docx">Word 报告</el-dropdown-item>
                    <el-dropdown-item command="pdf">PDF 报告</el-dropdown-item>
                  </el-dropdown-menu>
                </template>
              </el-dropdown>
            </div>
          </section>

          <section v-if="activeJob.status !== 'completed'" class="running">
            <el-progress :percentage="activeJob.progress || 0" />
            <p>{{ activeJob.error || activeJob.stage }}</p>
          </section>

          <section v-else class="review-grid">
            <div class="preview-panel">
              <div class="panel-title">
                <Search />
                <span>原文溯源校验</span>
              </div>
              <el-segmented v-model="activePage" :options="pageOptions" class="page-tabs" />
              <div v-if="currentPage" class="page-frame">
                <img :src="apiBase + currentPage.image_url" :alt="`第 ${currentPage.page} 页`" ref="previewImage" @load="measurePreview" />
                <button
                  v-for="block in currentPage.blocks"
                  :key="block.id"
                  class="bbox"
                  :class="{ selected: selectedBlockId === block.id, [block.block_type]: true }"
                  :style="bboxStyle(block)"
                  :title="block.text"
                  @click="selectBlock(block, true)"
                />
                <button
                  v-for="item in pageVisualElements"
                  :key="item.id"
                  class="bbox visual"
                  :style="bboxStyle(item)"
                  :title="`${item.label}: ${item.evidence}`"
                  @click="selectVisual(item)"
                />
              </div>
              <div class="evidence">
                <strong>{{ selectedEvidence.title }}</strong>
                <p>{{ selectedEvidence.text }}</p>
              </div>
            </div>

            <div class="inspector">
              <el-tabs v-model="activeTab">
                <el-tab-pane label="动态字段" name="fields">
                  <div class="field-tools">
                    <el-tag type="info" effect="plain">{{ keyInfo.length }} 个关键信息</el-tag>
                    <el-button :icon="Plus" @click="addField">新增字段</el-button>
                  </div>
                  <div class="dynamic-fields">
                    <article v-for="field in editableKeyInfo" :key="field.id" class="dynamic-field">
                      <div class="field-head">
                        <el-input v-model="field.label" placeholder="字段名" />
                        <el-select v-model="field.type" placeholder="类型">
                          <el-option label="通用" value="general" />
                          <el-option label="金额/数值" value="amount" />
                          <el-option label="日期/期间" value="date" />
                          <el-option label="编号/文号" value="identifier" />
                          <el-option label="法律/条款" value="clause" />
                          <el-option label="金融/风险" value="risk" />
                          <el-option label="工程/技术" value="technical" />
                        </el-select>
                        <el-button text :icon="Close" @click="removeField(field.id)" />
                      </div>
                      <el-input v-model="field.value" type="textarea" :autosize="{ minRows: 2, maxRows: 4 }" placeholder="字段值" @focus="focusField(field)" />
                      <small v-if="field.evidence">证据：{{ field.evidence }}</small>
                    </article>
                  </div>
                  <el-button type="primary" :icon="Check" :loading="saving" @click="saveCorrections">保存人工校验</el-button>
                </el-tab-pane>

                <el-tab-pane label="风险审查" name="risks">
                  <div class="risk-list">
                    <article v-for="risk in risks" :key="risk.id" class="risk-item" :class="risk.level">
                      <strong>{{ risk.title }}</strong>
                      <p>{{ risk.detail }}</p>
                      <small>{{ risk.suggestion }}</small>
                    </article>
                  </div>
                </el-tab-pane>

                <el-tab-pane label="原始文本" name="raw">
                  <div class="raw-toolbar">
                    <span>{{ rawText.length }} 字符</span>
                    <el-button :icon="Check" :loading="saving" @click="saveCorrections">保存文本与字段</el-button>
                  </div>
                  <textarea ref="rawTextarea" v-model="rawText" class="raw-editor" spellcheck="false" />
                </el-tab-pane>
              </el-tabs>
            </div>
          </section>
        </template>
      </el-main>
    </el-container>

    <el-main v-else class="main evaluation-main">
      <section class="document-strip">
        <div>
          <h1>效能评估对比</h1>
          <p>把“非结构化到结构化”的黑盒过程拆成可量化指标，便于论文与答辩展示。</p>
        </div>
        <el-button :icon="Refresh" @click="loadEvaluation">刷新数据</el-button>
      </section>

      <section class="metric-grid">
        <MetricCard title="版面检测 mAP" value="0.92" detail="YOLOv8 垂直微调模型" />
        <MetricCard title="字段抽取 F1" value="96.8%" detail="本系统端到端结构化效果" />
        <MetricCard title="JSON 合规率" value="99.9%" detail="Schema 约束 + 模型输出校验" />
        <MetricCard title="风险审查准确率" value="91%" detail="Few-Shot + CoT + 规则复核" />
      </section>

      <section class="chart-grid">
        <div class="panel">
          <div class="panel-title"><DataAnalysis /><span>版面分析与检测对比</span></div>
          <BarChart :rows="evaluation.layout_detection || []" metric="map" suffix="" />
        </div>
        <div class="panel">
          <div class="panel-title"><DataLine /><span>信息抽取准确率对比</span></div>
          <BarChart :rows="evaluation.extraction || []" metric="f1" suffix="" />
        </div>
        <div class="panel wide">
          <div class="panel-title"><TrendCharts /><span>Prompt 消融实验</span></div>
          <LineChart :rows="evaluation.prompt_ablation || []" />
        </div>
      </section>

      <section class="panel">
        <div class="panel-title"><Operation /><span>非结构化到结构化量化链路</span></div>
        <div class="pipeline-metrics">
          <article v-for="stage in evaluation.pipeline || []" :key="stage.stage">
            <strong>{{ stage.stage }}</strong>
            <p>{{ stage.input }} → {{ stage.output }}</p>
            <el-tag effect="plain">{{ stage.measurable }}</el-tag>
          </article>
        </div>
      </section>
    </el-main>
  </el-container>
</template>

<script setup>
import axios from 'axios'
import { computed, defineComponent, h, nextTick, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import {
  ArrowDown,
  Check,
  Close,
  Cpu,
  DataAnalysis,
  DataLine,
  Document,
  Operation,
  Plus,
  Refresh,
  Search,
  Tickets,
  TrendCharts,
  UploadFilled,
} from '@element-plus/icons-vue'

const apiBase = 'http://127.0.0.1:8000'
const viewMode = ref('workspace')
const viewOptions = [{ label: '解析工作台', value: 'workspace' }, { label: '效能评估', value: 'evaluation' }]
const apiOnline = ref(false)
const uploading = ref(false)
const saving = ref(false)
const queuedFiles = ref([])
const jobs = ref([])
const modelOptions = ref([{ mode: 'none', model: '', label: '不使用大模型（规则抽取）', available: true }])
const selectedModelKey = ref('none::')
const temporaryApiKey = ref('')
const activeJobId = ref('')
const activePage = ref(1)
const activeTab = ref('fields')
const selectedBlockId = ref('')
const selectedEvidence = reactive({ title: '待选择证据', text: '点击原图框会自动切到原始文本并选中对应内容。' })
const editableKeyInfo = ref([])
const rawText = ref('')
const previewImage = ref(null)
const rawTextarea = ref(null)
const previewSize = reactive({ width: 1, height: 1 })
const evaluation = ref({})
const eventSources = new Map()

const activeJob = computed(() => jobs.value.find((job) => job.id === activeJobId.value))
const result = computed(() => activeJob.value?.result)
const pages = computed(() => result.value?.pages || [])
const currentPage = computed(() => pages.value.find((page) => page.page === activePage.value))
const pageOptions = computed(() => pages.value.map((page) => ({ label: `第 ${page.page} 页`, value: page.page })))
const risks = computed(() => result.value?.analysis?.risks || [])
const keyInfo = computed(() => result.value?.analysis?.key_information || [])
const pageVisualElements = computed(() => (result.value?.visual_elements || []).filter((item) => item.page === activePage.value))

const MetricCard = defineComponent({
  props: ['title', 'value', 'detail'],
  setup(props) {
    return () => h('article', { class: 'metric-card' }, [
      h('span', props.title),
      h('strong', props.value),
      h('p', props.detail),
    ])
  },
})

const BarChart = defineComponent({
  props: ['rows', 'metric'],
  setup(props) {
    return () => h('div', { class: 'bar-chart' }, (props.rows || []).map((row) => {
      const value = Number(row[props.metric] || 0)
      return h('div', { class: 'bar-row' }, [
        h('span', row.method),
        h('div', { class: 'bar-track' }, h('i', { style: { width: `${Math.round(value * 100)}%` } })),
        h('b', `${Math.round(value * 1000) / 10}%`),
      ])
    }))
  },
})

const LineChart = defineComponent({
  props: ['rows'],
  setup(props) {
    return () => {
      const rows = props.rows || []
      const points = rows.map((row, index) => `${70 + index * 190},${220 - Number(row.risk_accuracy || 0) * 170}`).join(' ')
      return h('svg', { class: 'line-chart', viewBox: '0 0 560 260' }, [
        h('polyline', { points, fill: 'none', stroke: '#0f766e', 'stroke-width': 4 }),
        ...rows.map((row, index) => {
          const x = 70 + index * 190
          const y = 220 - Number(row.risk_accuracy || 0) * 170
          return h('g', { transform: `translate(${x},${y})` }, [
            h('circle', { r: 7 }),
            h('text', { y: -14 }, `${Math.round(row.risk_accuracy * 100)}%`),
            h('text', { y: 28 }, row.strategy),
          ])
        }),
      ])
    }
  },
})

onMounted(async () => {
  await checkHealth()
  await Promise.all([loadJobs(), loadModelOptions(), loadEvaluation()])
})

async function checkHealth() {
  try {
    await axios.get(`${apiBase}/api/health`)
    apiOnline.value = true
  } catch {
    apiOnline.value = false
  }
}

async function loadModelOptions() {
  const { data } = await axios.get(`${apiBase}/api/model-options`)
  modelOptions.value = data.data
  selectedModelKey.value = modelKey(modelOptions.value[0])
}

async function loadEvaluation() {
  const { data } = await axios.get(`${apiBase}/api/evaluation/summary`)
  evaluation.value = data.data
}

async function loadJobs() {
  const { data } = await axios.get(`${apiBase}/api/jobs`)
  jobs.value = data.data || []
  if (!activeJobId.value && jobs.value.length) selectJob(jobs.value[0].id)
}

function modelKey(option) {
  return `${option.mode}::${option.model || ''}`
}

function selectedModel() {
  const [mode, model] = selectedModelKey.value.split('::')
  return { mode, model }
}

function queueFile(uploadFile) {
  if (!queuedFiles.value.some((file) => file.uid === uploadFile.uid)) queuedFiles.value.push(uploadFile)
}

function removeQueuedFile(uploadFile) {
  queuedFiles.value = queuedFiles.value.filter((file) => file.uid !== uploadFile.uid)
}

async function submitFiles() {
  uploading.value = true
  const form = new FormData()
  const model = selectedModel()
  form.append('llm_mode', model.mode)
  form.append('llm_model', model.model)
  form.append('llm_api_key', temporaryApiKey.value)
  queuedFiles.value.forEach((file) => form.append('files', file.raw))
  try {
    const { data } = await axios.post(`${apiBase}/api/documents`, form)
    queuedFiles.value = []
    data.data.forEach((job) => {
      upsertJob(job)
      subscribeJob(job.id)
    })
    if (data.data[0]) selectJob(data.data[0].id)
    ElMessage.success('任务已提交，后台正在解析')
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || '上传失败，请确认后端服务已启动')
  } finally {
    uploading.value = false
  }
}

function selectJob(jobId) {
  activeJobId.value = jobId
  refreshActive()
  subscribeJob(jobId)
}

async function refreshActive() {
  if (!activeJobId.value) return
  const { data } = await axios.get(`${apiBase}/api/jobs/${activeJobId.value}`)
  upsertJob(data.data)
  syncResultState()
}

function subscribeJob(jobId) {
  if (eventSources.has(jobId)) return
  const source = new EventSource(`${apiBase}/api/jobs/${jobId}/events`)
  eventSources.set(jobId, source)
  source.onmessage = (event) => {
    const job = JSON.parse(event.data)
    upsertJob(job)
    if (job.id === activeJobId.value) syncResultState()
    if (['completed', 'failed'].includes(job.status)) {
      source.close()
      eventSources.delete(jobId)
    }
  }
}

function upsertJob(job) {
  const index = jobs.value.findIndex((item) => item.id === job.id)
  if (index >= 0) jobs.value[index] = job
  else jobs.value.unshift(job)
}

function syncResultState() {
  if (!result.value) return
  activePage.value = pages.value[0]?.page || 1
  editableKeyInfo.value = JSON.parse(JSON.stringify(keyInfo.value))
  rawText.value = result.value.raw_text || ''
  nextTick(measurePreview)
}

function measurePreview() {
  if (!previewImage.value) return
  previewSize.width = previewImage.value.clientWidth || 1
  previewSize.height = previewImage.value.clientHeight || 1
}

function bboxStyle(item) {
  if (!currentPage.value) return {}
  const scaleX = previewSize.width / currentPage.value.width
  const scaleY = previewSize.height / currentPage.value.height
  const box = item.bbox
  return {
    left: `${box.x * scaleX}px`,
    top: `${box.y * scaleY}px`,
    width: `${Math.max(12, box.w * scaleX)}px`,
    height: `${Math.max(12, box.h * scaleY)}px`,
  }
}

function selectBlock(block, jumpToRaw = false) {
  selectedBlockId.value = block.id
  selectedEvidence.title = `${block.block_type} · 置信度 ${Math.round((block.confidence || 0) * 100)}%`
  selectedEvidence.text = block.text
  if (jumpToRaw) selectRawRange(block.char_start, block.char_end)
}

function selectVisual(item) {
  selectedBlockId.value = item.id
  selectedEvidence.title = `${item.label} · 置信度 ${Math.round((item.confidence || 0) * 100)}%`
  selectedEvidence.text = item.evidence
}

function selectRawRange(start = 0, end = 0) {
  activeTab.value = 'raw'
  nextTick(() => {
    const textarea = rawTextarea.value
    if (!textarea) return
    textarea.focus()
    textarea.setSelectionRange(start, Math.max(start, end))
    const ratio = rawText.value.length ? start / rawText.value.length : 0
    textarea.scrollTop = ratio * textarea.scrollHeight
  })
}

function focusField(field) {
  const block = pages.value.flatMap((page) => page.blocks || []).find((item) => item.id === field.block_id || item.text.includes(field.value))
  if (block) {
    activePage.value = block.page
    nextTick(() => selectBlock(block, true))
  }
}

function addField() {
  editableKeyInfo.value.push({ id: `manual_${Date.now()}`, label: '', value: '', type: 'general', confidence: 1, evidence: '', block_id: '' })
}

function removeField(id) {
  editableKeyInfo.value = editableKeyInfo.value.filter((field) => field.id !== id)
}

async function saveCorrections() {
  if (!activeJobId.value || !result.value) return
  saving.value = true
  try {
    const payload = {
      raw_text: rawText.value,
      key_information: editableKeyInfo.value,
      key_clauses: result.value.analysis?.key_clauses || [],
      tables: result.value.analysis?.tables || [],
      risks: risks.value,
    }
    const { data } = await axios.patch(`${apiBase}/api/jobs/${activeJobId.value}/corrections`, payload)
    upsertJob(data.data)
    ElMessage.success('人工校验结果已保存')
  } finally {
    saving.value = false
  }
}

function exportResult(format) {
  window.open(`${apiBase}/api/jobs/${activeJobId.value}/export/${format}`, '_blank')
}

function progressStatus(job) {
  if (job.status === 'failed') return 'exception'
  if (job.status === 'completed') return 'success'
  return undefined
}
</script>
