# 毕业设计系统方案

## 课题定位

系统面向海量复杂版式文档“读不懂、审不快、管不精”的工程痛点，以多模态大模型为认知引擎，结合图像预处理、OCR、版面分析、规则审查和人工校验闭环，实现非结构化文档到半结构化数据的端到端转换。

## 总体架构

```mermaid
flowchart LR
  A["批量上传"] --> B["异步任务调度"]
  B --> C["自适应预处理"]
  C --> D["OCR/文本块提取"]
  D --> E["版面分析与视觉要素检测"]
  E --> F["DeepSeek/规则语义抽取"]
  F --> G["合规审查"]
G --> H["人工纠错、原文编辑与视觉溯源"]
H --> I["JSON/Word/PDF导出"]
G --> J["效能评估与对照实验图表"]
```

后端采用 FastAPI + 后台任务的轻量异步架构，接口层与 AI 推理流水线解耦；前端采用 Vue 3 + Element Plus，提供工作台式交互界面。当前版本保留 Celery + Redis 的扩展边界：`services/pipeline.py` 中的任务可迁移为 Celery task，`services/job_store.py` 可替换为 Redis/数据库。

## 核心模块设计

### 1. 复杂场景文档自适应预处理模块

实现位置：`services/preprocess_service.py`

模块对扫描图片进行灰度化、非局部均值去噪、CLAHE 对比度增强和轻量倾斜校正，改善传真件、陈旧合同、低对比度图片的 OCR 输入质量。后续可接入 Real-ESRGAN 作为超分辨率增强分支。

### 2. 垂直领域视觉要素检测模块

实现位置：`services/layout_service.py`

当前工程实现了可展示的轻量视觉检测：红色连通域识别疑似公章，关键词和版面块特征识别表格/技术参数区，强制性词汇识别规范条款。毕业论文中可将其描述为 YOLOv8 微调模块的工程占位与对照基线，后续替换模型输出时只需保持 `VisualElement` 数据结构。

### 3. 多模态语义提取与合规审查双引擎

实现位置：`services/llm_service.py`、`services/compliance_service.py`

语义抽取采用“模型可选、规则降级”的双路径设计。用户可在解析前选择 DeepSeek、Qwen、OpenAI 兼容模型，也可完全不使用大模型。系统输出不再固定为甲方、乙方、金额，而是生成 `key_information` 动态关键信息列表，适配法律、金融、工程管养规范等多类型文档。规则审查负责硬约束校验，例如合同类文档缺少签章、金融材料缺少风险等级、规范类文档缺少强制性条款或技术指标等。

### 4. 高并发交互与人机协同纠错

实现位置：`main.py`、`frontend/src/App.vue`

上传接口创建后台解析任务，前端通过 SSE 接收进度推送。解析完成后，系统展示原文图片、OCR 块坐标和视觉要素框。用户点击 Bounding Box 后，系统会自动切换到原始文本编辑区并选中对应文本片段；用户可同时修正结构化字段和 OCR 原始文本，形成可追溯的人机协同闭环。

### 5. 效能评估与对照实验

实现位置：`GET /api/evaluation/summary`、`frontend/src/App.vue`

系统内置效能评估页面，将“非结构化到结构化”的过程拆解为版面检测、字段抽取、JSON 合规率、Prompt 消融实验和端到端流水线指标。答辩时可展示 OpenCV 基线、通用模型和垂直微调模型的 mAP 对比，以及正则、轻量模型和本系统架构的字段抽取 F1 对比。

### 6. 多格式导出

实现位置：`services/export_service.py`

系统支持 JSON、Word、PDF 导出，满足归档、审查报告和后续业务系统对接需求。

## 可扩展方向

- 将 `job_store` 替换为 PostgreSQL/MySQL，并为任务结果建立索引。
- 将 `document_pipeline.process` 封装为 Celery task，使用 Redis 作为 broker 与进度缓存。
- 将 `layout_service` 的启发式检测替换为 YOLOv8/RT-DETR 推理服务。
- 增加标注工具与数据集管理页面，用于管养规范私有数据集持续迭代。
- 接入权限控制、文件脱敏、水印和审计日志，满足数据安全与版权保护要求。
