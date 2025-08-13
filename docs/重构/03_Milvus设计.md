# 03_Milvus设计.md

## Milvus向量集合设计

基于现有33字段架构优化Milvus向量集合，提升向量搜索性能和存储效率。

### 设计目标

1. **简化字段结构**：减少冗余字段，专注核心向量搜索需求
2. **提升查询性能**：优化索引配置和分区策略
3. **降低存储成本**：合理设计字段类型和压缩策略
4. **增强扩展性**：支持多向量类型和动态模式

### 核心集合设计

#### 1. PDF_EMBEDDINGS（PDF文档向量集合）

```python
# 集合schema定义
from pymilvus import CollectionSchema, FieldSchema, DataType

def create_pdf_embeddings_schema():
    fields = [
        # 主键字段
        FieldSchema(name="chunk_id", dtype=DataType.VARCHAR, max_length=36, is_primary=True),
        
        # 关联字段
        FieldSchema(name="doc_id", dtype=DataType.VARCHAR, max_length=36),
        FieldSchema(name="stock_code", dtype=DataType.VARCHAR, max_length=10),
        
        # 向量字段
        FieldSchema(name="embedding", dtype=DataType.FLOAT_VECTOR, dim=4096),
        
        # 文本内容（用于返回结果）
        FieldSchema(name="text", dtype=DataType.VARCHAR, max_length=8192),
        FieldSchema(name="text_hash", dtype=DataType.VARCHAR, max_length=64),
        
        # 位置信息
        FieldSchema(name="page_no", dtype=DataType.INT16),
        FieldSchema(name="chunk_index", dtype=DataType.INT32),
        FieldSchema(name="bbox", dtype=DataType.JSON),  # [x1,y1,x2,y2]
        
        # 业务分类
        FieldSchema(name="event_type", dtype=DataType.VARCHAR, max_length=50),
        FieldSchema(name="chunk_type", dtype=DataType.VARCHAR, max_length=20),  # paragraph/table/title
        
        # 元数据
        FieldSchema(name="confidence", dtype=DataType.FLOAT),
        FieldSchema(name="created_at", dtype=DataType.INT64),  # Unix timestamp
        
        # 业务特定字段（JSON存储）
        FieldSchema(name="business_metadata", dtype=DataType.JSON)
    ]
    
    schema = CollectionSchema(
        fields=fields,
        description="PDF文档向量集合 - 优化版"
    )
    
    return schema

# 创建集合
collection = Collection(
    name="pdf_embeddings_v2",
    schema=create_pdf_embeddings_schema()
)
```

**设计说明**：
- 减少字段数量：从33个字段减少到13个核心字段
- 使用JSON字段：将业务特定数据存储在business_metadata中
- 优化数据类型：使用更紧凑的数据类型
- 简化向量结构：专注于向量搜索核心功能

#### 2. 索引配置优化

```python
# 向量索引配置
index_params = {
    "metric_type": "L2",
    "index_type": "IVF_PQ",
    "params": {
        "nlist": 1024,      # 聚类中心数量
        "m": 16,            # PQ分段数
        "nbits": 8          # 每段编码位数
    }
}

# 创建向量索引
collection.create_index("embedding", index_params)

# 标量字段索引
collection.create_index("doc_id")
collection.create_index("stock_code") 
collection.create_index("event_type")
collection.create_index("created_at")
```

**索引优化说明**：
- 使用IVF_PQ索引：平衡搜索精度和存储成本
- 优化参数设置：基于数据量和查询模式调优
- 标量索引：为常用过滤字段创建索引

#### 3. 分区策略

```python
# 按股票代码分区
def create_partitions(collection):
    # 主要港股代码分区
    major_stocks = ["00700", "00388", "01810", "00941", "02318"]
    
    for stock_code in major_stocks:
        partition_name = f"stock_{stock_code}"
        collection.create_partition(partition_name)
    
    # 其他股票分区
    collection.create_partition("stock_others")
    
    # 按时间分区（可选）
    current_year = datetime.now().year
    for year in range(current_year - 2, current_year + 1):
        collection.create_partition(f"year_{year}")

create_partitions(collection)
```

### 多向量集合设计

#### 1. FACT_EMBEDDINGS（事实向量集合）

专门存储结构化事实的向量表示：

```python
def create_fact_embeddings_schema():
    fields = [
        FieldSchema(name="fact_id", dtype=DataType.VARCHAR, max_length=36, is_primary=True),
        FieldSchema(name="doc_id", dtype=DataType.VARCHAR, max_length=36),
        FieldSchema(name="stock_code", dtype=DataType.VARCHAR, max_length=10),
        
        # 事实向量（较小维度）
        FieldSchema(name="fact_embedding", dtype=DataType.FLOAT_VECTOR, dim=1024),
        
        # 结构化数据
        FieldSchema(name="event_type", dtype=DataType.VARCHAR, max_length=50),
        FieldSchema(name="amount", dtype=DataType.DOUBLE),
        FieldSchema(name="date_value", dtype=DataType.INT64),
        FieldSchema(name="percentage", dtype=DataType.FLOAT),
        
        # 原始JSON数据
        FieldSchema(name="payload", dtype=DataType.JSON),
        FieldSchema(name="confidence", dtype=DataType.FLOAT),
        FieldSchema(name="created_at", dtype=DataType.INT64)
    ]
    
    return CollectionSchema(fields=fields, description="结构化事实向量集合")
```

#### 2. TITLE_EMBEDDINGS（标题向量集合）

专门用于标题和关键词搜索：

```python
def create_title_embeddings_schema():
    fields = [
        FieldSchema(name="title_id", dtype=DataType.VARCHAR, max_length=36, is_primary=True),
        FieldSchema(name="doc_id", dtype=DataType.VARCHAR, max_length=36),
        FieldSchema(name="stock_code", dtype=DataType.VARCHAR, max_length=10),
        
        # 标题向量（中等维度）
        FieldSchema(name="title_embedding", dtype=DataType.FLOAT_VECTOR, dim=2048),
        
        # 标题文本
        FieldSchema(name="title_text", dtype=DataType.VARCHAR, max_length=512),
        FieldSchema(name="keywords", dtype=DataType.JSON),  # 提取的关键词
        
        # 分类信息
        FieldSchema(name="category", dtype=DataType.VARCHAR, max_length=100),
        FieldSchema(name="level", dtype=DataType.INT8),  # 标题级别
        FieldSchema(name="created_at", dtype=DataType.INT64)
    ]
    
    return CollectionSchema(fields=fields, description="标题向量集合")
```

### 性能优化配置

#### 1. 连接池配置

```python
# milvus_config.py
class OptimizedMilvusConfig:
    def __init__(self):
        self.connection_config = {
            "host": "localhost",
            "port": 19530,
            "pool_size": 20,  # 连接池大小
            "timeout": 30,
            "retry_times": 3,
            "retry_interval": 1
        }
        
        self.search_config = {
            "nprobe": 64,  # 搜索聚类数
            "topk": 100,   # 返回结果数
            "metric_type": "L2",
            "round_decimal": 4
        }
        
        self.index_config = {
            "index_type": "IVF_PQ",
            "nlist": 1024,
            "m": 16,
            "nbits": 8
        }
```

#### 2. 批量操作优化

```python
class BatchVectorOperations:
    def __init__(self, collection, batch_size=1000):
        self.collection = collection
        self.batch_size = batch_size
        self.buffer = []
    
    def add_vector(self, vector_data):
        """添加向量到缓冲区"""
        self.buffer.append(vector_data)
        
        if len(self.buffer) >= self.batch_size:
            self.flush()
    
    def flush(self):
        """批量插入向量"""
        if not self.buffer:
            return
        
        try:
            # 准备批量数据
            batch_data = self._prepare_batch_data(self.buffer)
            
            # 批量插入
            insert_result = self.collection.insert(batch_data)
            
            # 清空缓冲区
            self.buffer = []
            
            return insert_result
            
        except Exception as e:
            logger.error(f"批量插入失败: {e}")
            raise
    
    def _prepare_batch_data(self, buffer):
        """准备批量数据"""
        # 按字段组织数据
        fields_data = {}
        schema = self.collection.schema
        
        for field in schema.fields:
            field_name = field.name
            fields_data[field_name] = []
        
        # 填充数据
        for item in buffer:
            for field_name in fields_data:
                fields_data[field_name].append(item.get(field_name))
        
        return list(fields_data.values())
```

#### 3. 智能搜索策略

```python
class IntelligentSearch:
    def __init__(self, collection):
        self.collection = collection
    
    def hybrid_search(self, query_text, filters=None, top_k=10):
        """混合搜索：向量搜索 + 标量过滤"""
        
        # 1. 生成查询向量
        query_embedding = self._generate_embedding(query_text)
        
        # 2. 构建搜索参数
        search_params = {
            "metric_type": "L2",
            "params": {"nprobe": 64}
        }
        
        # 3. 构建过滤表达式
        expr = self._build_filter_expression(filters)
        
        # 4. 执行搜索
        results = self.collection.search(
            data=[query_embedding],
            anns_field="embedding",
            param=search_params,
            limit=top_k,
            expr=expr,
            output_fields=["text", "doc_id", "stock_code", "confidence"]
        )
        
        return self._process_results(results)
    
    def _build_filter_expression(self, filters):
        """构建过滤表达式"""
        if not filters:
            return None
        
        expressions = []
        
        if "stock_codes" in filters:
            stock_codes = filters["stock_codes"]
            expr = f"stock_code in {stock_codes}"
            expressions.append(expr)
        
        if "date_range" in filters:
            start_date, end_date = filters["date_range"]
            expr = f"created_at >= {start_date} and created_at <= {end_date}"
            expressions.append(expr)
        
        if "event_types" in filters:
            event_types = filters["event_types"]
            expr = f"event_type in {event_types}"
            expressions.append(expr)
        
        return " and ".join(expressions) if expressions else None
```

### 数据迁移策略

#### 1. 向量数据迁移

```python
class VectorMigration:
    def __init__(self, old_collection, new_collection):
        self.old_collection = old_collection
        self.new_collection = new_collection
        self.batch_size = 1000
    
    def migrate_vectors(self):
        """迁移向量数据"""
        
        # 1. 获取旧集合数据量
        total_count = self.old_collection.num_entities
        logger.info(f"开始迁移 {total_count} 条向量记录")
        
        # 2. 分批迁移
        offset = 0
        migrated_count = 0
        
        while offset < total_count:
            # 从旧集合读取数据
            old_data = self._read_batch(offset, self.batch_size)
            
            # 转换数据格式
            new_data = self._transform_data(old_data)
            
            # 插入新集合
            self.new_collection.insert(new_data)
            
            migrated_count += len(new_data[0])
            offset += self.batch_size
            
            logger.info(f"已迁移 {migrated_count}/{total_count} 条记录")
        
        # 3. 创建索引
        self._build_indexes()
        
        logger.info("向量数据迁移完成")
    
    def _transform_data(self, old_data):
        """转换数据格式"""
        # 从33字段转换到13字段
        new_data = []
        
        # 提取核心字段
        core_fields = [
            "chunk_id", "doc_id", "stock_code", "embedding",
            "text", "text_hash", "page_no", "chunk_index",
            "event_type", "chunk_type", "confidence", "created_at"
        ]
        
        for field in core_fields:
            if field in old_data:
                new_data.append(old_data[field])
            else:
                # 提供默认值
                new_data.append(self._get_default_value(field, len(old_data["chunk_id"])))
        
        # 构建business_metadata字段
        business_metadata = []
        for i in range(len(old_data["chunk_id"])):
            metadata = {}
            # 将非核心字段打包到metadata中
            for old_field in old_data:
                if old_field not in core_fields:
                    metadata[old_field] = old_data[old_field][i]
            business_metadata.append(metadata)
        
        new_data.append(business_metadata)
        
        return new_data
```

### 监控和维护

#### 1. 性能监控

```python
class MilvusMonitor:
    def __init__(self, collection):
        self.collection = collection
    
    def get_collection_stats(self):
        """获取集合统计信息"""
        stats = {
            "total_entities": self.collection.num_entities,
            "index_info": self.collection.indexes,
            "partitions": [p.name for p in self.collection.partitions],
            "schema": str(self.collection.schema)
        }
        
        return stats
    
    def monitor_search_performance(self, query, top_k=10, iterations=100):
        """监控搜索性能"""
        import time
        
        search_times = []
        
        for i in range(iterations):
            start_time = time.time()
            
            # 执行搜索
            results = self.collection.search(
                data=[query],
                anns_field="embedding",
                param={"metric_type": "L2", "params": {"nprobe": 64}},
                limit=top_k
            )
            
            end_time = time.time()
            search_times.append(end_time - start_time)
        
        return {
            "avg_time": sum(search_times) / len(search_times),
            "min_time": min(search_times),
            "max_time": max(search_times),
            "total_iterations": iterations
        }
```

#### 2. 自动优化

```python
class AutoOptimizer:
    def __init__(self, collection):
        self.collection = collection
    
    def optimize_index(self):
        """自动优化索引"""
        # 根据数据量和查询模式动态调整索引参数
        entity_count = self.collection.num_entities
        
        if entity_count > 1000000:
            # 大数据集使用更多聚类中心
            nlist = min(4096, entity_count // 1000)
        else:
            nlist = max(128, entity_count // 100)
        
        # 重建索引
        self.collection.drop_index()
        
        index_params = {
            "metric_type": "L2",
            "index_type": "IVF_PQ",
            "params": {"nlist": nlist, "m": 16, "nbits": 8}
        }
        
        self.collection.create_index("embedding", index_params)
        
    def compact_collection(self):
        """压缩集合，清理删除的数据"""
        self.collection.compact()
        
    def balance_partitions(self):
        """平衡分区数据分布"""
        # 实现分区重平衡逻辑
        pass
```

### 部署配置

#### 1. Docker配置

```yaml
# docker-compose.milvus.yml
version: '3.8'

services:
  milvus-etcd:
    container_name: milvus-etcd
    image: quay.io/coreos/etcd:v3.5.5
    environment:
      - ETCD_AUTO_COMPACTION_MODE=revision
      - ETCD_AUTO_COMPACTION_RETENTION=1000
      - ETCD_QUOTA_BACKEND_BYTES=4294967296
      - ETCD_SNAPSHOT_COUNT=50000
    volumes:
      - ${DOCKER_VOLUME_DIRECTORY:-.}/volumes/etcd:/etcd
    command: etcd -advertise-client-urls=http://127.0.0.1:2379 -listen-client-urls http://0.0.0.0:2379 --data-dir /etcd

  milvus-minio:
    container_name: milvus-minio
    image: minio/minio:RELEASE.2023-03-20T20-16-18Z
    environment:
      MINIO_ACCESS_KEY: minioadmin
      MINIO_SECRET_KEY: minioadmin
    ports:
      - "9001:9001"
      - "9000:9000"
    volumes:
      - ${DOCKER_VOLUME_DIRECTORY:-.}/volumes/minio:/minio_data
    command: minio server /minio_data --console-address ":9001"

  milvus-standalone:
    container_name: milvus-standalone
    image: milvusdb/milvus:v2.3.0
    command: ["milvus", "run", "standalone"]
    environment:
      ETCD_ENDPOINTS: milvus-etcd:2379
      MINIO_ADDRESS: milvus-minio:9000
    volumes:
      - ${DOCKER_VOLUME_DIRECTORY:-.}/volumes/milvus:/var/lib/milvus
      - ${DOCKER_VOLUME_DIRECTORY:-.}/configs/milvus.yaml:/milvus/configs/milvus.yaml
    ports:
      - "19530:19530"
      - "9091:9091"
    depends_on:
      - "milvus-etcd"
      - "milvus-minio"

  milvus-attu:
    container_name: milvus-attu
    image: zilliz/attu:v2.3.0
    environment:
      MILVUS_URL: milvus-standalone:19530
    ports:
      - "3000:3000"
    depends_on:
      - "milvus-standalone"
```

#### 2. 性能调优配置

```yaml
# milvus.yaml
etcd:
  endpoints:
    - milvus-etcd:2379

minio:
  address: milvus-minio
  port: 9000
  accessKeyID: minioadmin
  secretAccessKey: minioadmin
  useSSL: false
  bucketName: a-bucket

common:
  defaultPartitionName: _default
  defaultIndexName: _default_idx
  retentionDuration: 432000
  entityExpiration: -1

rootCoord:
  dmlChannelNum: 256
  maxPartitionNum: 4096
  minSegmentSizeToEnableIndex: 1024

dataCoord:
  segment:
    maxSize: 1024
    sealProportion: 0.12
    assignmentExpiration: 2000
  enableCompaction: true
  enableGarbageCollection: true

dataNode:
  dataSync:
    flowGraph:
      maxQueueLength: 1024
      maxParallelism: 1024

queryCoord:
  autoHandoff: true
  autoBalance: true

queryNode:
  cacheSize: 32
  loadMemoryUsageFactor: 1
  enableDisk: true
  diskCapacityLimit: 50

indexCoord:
  enableIndex: true

indexNode:
  enableDisk: true
  maxDiskUsagePercentage: 95
```

这个Milvus设计文档提供了完整的向量数据库重构方案，包括集合设计、性能优化、数据迁移和部署配置等各个方面。 