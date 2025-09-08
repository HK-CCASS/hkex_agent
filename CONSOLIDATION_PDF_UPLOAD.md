# 合股PDF上传功能说明

## 📊 功能概览

为HKEX Agent系统新增了专门的合股PDF文档上传和处理功能，支持：
- ✅ 合股相关PDF文件的智能识别和筛选
- ✅ 批量上传和目录结构保持
- ✅ 与现有文档处理流水线的无缝集成
- ✅ 完整的错误处理和进度跟踪

## 🔧 新增工具

### 1. 专用合股PDF上传脚本
**文件**: `scripts/upload_consolidation_only.py`

#### 功能特性
- 🎯 **智能识别**: 基于关键词自动识别合股相关PDF
- 📁 **结构保持**: 维护原始目录结构
- 🚀 **批量处理**: 支持大规模PDF文件上传
- 📊 **详细统计**: 提供完整的处理结果报告

#### 支持的合股关键词
```python
CONSOLIDATION_KEYWORDS = [
    '合股', '股份合并', 'consolidation', 'CONSOLIDATION',
    '股本合并', '合併', '合并股份', 'share consolidation',
    '股份重组', 'reorganization', '股本重组',
    '合併股份', '股份縮減', 'capital reduction'
]
```

### 2. 增强的文档处理脚本
**文件**: `scripts/process_documents.py`

新增 `--consolidation-only` 参数，支持只处理合股相关PDF文件。

## 💡 使用示例

### 1. 专用合股PDF上传

#### 基础上传
```bash
# 上传所有合股PDF
python3 scripts/upload_consolidation_only.py \
  --source-dir /path/to/source/pdfs \
  --target-dir /path/to/target/pdfs
```

#### 指定股票代码
```bash
# 上传特定股票的合股PDF
python3 scripts/upload_consolidation_only.py \
  --source-dir /path/to/source/pdfs \
  --target-dir /path/to/target/pdfs \
  --stock-codes 00036 00700 00328
```

#### 从文件读取股票代码
```bash
# 从文件读取股票代码列表
python3 scripts/upload_consolidation_only.py \
  --source-dir /path/to/source/pdfs \
  --target-dir /path/to/target/pdfs \
  --stock-codes-file target_stocks.txt
```

#### 测试模式
```bash
# 测试模式（只处理5个文件）
python3 scripts/upload_consolidation_only.py \
  --source-dir /path/to/source/pdfs \
  --target-dir /path/to/target/pdfs \
  --test-mode
```

#### 限制文件数量
```bash
# 限制最大上传文件数
python3 scripts/upload_consolidation_only.py \
  --source-dir /path/to/source/pdfs \
  --target-dir /path/to/target/pdfs \
  --max-files 100
```

### 2. 合股PDF文档处理和向量化

#### 只处理合股PDF
```bash
# 处理合股相关PDF并向量化
python3 scripts/process_documents.py \
  --pdf-dir /Users/ericp/PycharmProjects/ANNPDF/HKEX \
  --consolidation-only \
  --batch-size 15 \
  --max-concurrent 10
```

#### 指定股票代码处理
```bash
# 处理特定股票的合股PDF
python3 scripts/process_documents.py \
  --pdf-dir /Users/ericp/PycharmProjects/ANNPDF/HKEX \
  --consolidation-only \
  --stock-codes 00036 00700 \
  --max-files 50
```

#### 测试模式处理
```bash
# 测试模式（少量文件）
python3 scripts/process_documents.py \
  --pdf-dir /Users/ericp/PycharmProjects/ANNPDF/HKEX \
  --consolidation-only \
  --test-mode
```

#### 断点续传模式
```bash
# 启用断点续传
python3 scripts/process_documents.py \
  --pdf-dir /Users/ericp/PycharmProjects/ANNPDF/HKEX \
  --consolidation-only \
  --resume
```

## 📊 输出示例

### 上传结果统计
```
🎉 合股PDF上传完成!
📊 统计结果:
  找到文件: 45
  成功上传: 42
  跳过文件: 3
  失败文件: 0
```

### 处理结果统计
```
🎉 处理完成!
📊 统计信息:
  总文件: 42
  成功: 42
  失败: 0
  向量化chunks: 1,256
  跳过chunks: 0
  总耗时: 145.32秒
```

## 🔍 工作流程

### 完整的合股PDF处理流程
```bash
# 1. 上传合股PDF文件
python3 scripts/upload_consolidation_only.py \
  --source-dir /external/pdf/source \
  --target-dir /Users/ericp/PycharmProjects/ANNPDF/HKEX \
  --stock-codes-file target_stocks.txt

# 2. 处理和向量化合股PDF
python3 scripts/process_documents.py \
  --pdf-dir /Users/ericp/PycharmProjects/ANNPDF/HKEX \
  --consolidation-only \
  --resume \
  --batch-size 20 \
  --max-concurrent 8

# 3. 验证合股Agent可用性
curl -X POST "http://localhost:8188/tools/analyze-consolidation?stock_code=00036.hk"
```

## 🎯 与现有系统集成

### MCP工具支持
合股PDF上传后，可直接通过MCP工具使用：

```bash
# 合股分析
curl -X POST "http://localhost:8188/tools/analyze-consolidation" \
  -d "stock_code=00036.hk&include_raw_data=true"
```

### Agent架构兼容
- ✅ **ConsolidationExpertV1**: 完全支持新上传的PDF数据
- ✅ **向量搜索**: 自动索引新PDF内容  
- ✅ **ClickHouse集成**: 基础数据与PDF数据联合分析

## 🐛 故障排除

### 常见问题

1. **找不到合股PDF文件**
   - 检查关键词是否在文件名或路径中
   - 验证源目录路径是否正确
   - 使用 `--test-mode` 进行小规模测试

2. **上传失败**
   - 检查目标目录写入权限
   - 确认磁盘空间充足
   - 查看详细日志文件

3. **处理超时**
   - 减少 `--max-concurrent` 值
   - 增加 `--batch-size` 以减少批次数
   - 使用 `--max-files` 限制处理数量

### 日志文件
- **上传日志**: `consolidation_upload.log`
- **处理日志**: `document_processing.log`

## 📈 性能建议

- **上传阶段**: 使用SSD存储以提高I/O性能
- **处理阶段**: 调整 `--batch-size` 和 `--max-concurrent` 参数
- **并发控制**: 根据系统资源调整并发数量
- **分批处理**: 大量文件时使用 `--batch-files` 参数

---

*该功能已完全集成到HKEX Agent系统中，支持合股Expert V1的完整分析流程*
