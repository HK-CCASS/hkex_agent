# 02_ClickHouse设计.md

## ClickHouse表结构设计

基于用户提供的ER图，设计ClickHouse表结构以替代现有SQLite数据库。

### 设计原则

1. **列式存储优化**：针对OLAP查询优化列结构
2. **分区策略**：基于时间和股票代码分区
3. **索引优化**：合理使用主键和跳数索引
4. **数据类型优化**：选择最适合的ClickHouse数据类型

### 核心表设计

#### 1. WATCHLIST（关注清单表）

```sql
CREATE TABLE watchlist (
    stock_code String,
    start_date Date,
    end_date Nullable(Date),
    event_types Array(String),
    created_at DateTime DEFAULT now()
) ENGINE = MergeTree()
PARTITION BY toYYYYMM(start_date)
ORDER BY (stock_code, start_date)
SETTINGS index_granularity = 8192;
```

**设计说明**：
- 按关注起始日期月份分区
- 主键包含股票代码和起始日期
- event_types使用Array类型存储多个事件类型

#### 2. ANN_DOCS（公告文档表）

```sql
CREATE TABLE ann_docs (
    doc_id String,
    stock_code String,
    company_name String,
    event_type Array(String),
    publish_date Date,
    title String,
    source_url String,
    file_sha256 FixedString(64),
    page_count UInt16,
    storage_path String,
    created_at DateTime DEFAULT now(),
    updated_at DateTime DEFAULT now()
) ENGINE = MergeTree()
PARTITION BY (toYYYYMM(publish_date), stock_code)
ORDER BY (doc_id, publish_date, stock_code)
PRIMARY KEY doc_id
SETTINGS index_granularity = 8192;

-- 创建跳数索引加速查询
CREATE INDEX idx_stock_code ON ann_docs (stock_code) TYPE bloom_filter GRANULARITY 1;
CREATE INDEX idx_event_type ON ann_docs (event_type) TYPE bloom_filter GRANULARITY 1;
CREATE INDEX idx_title ON ann_docs (title) TYPE tokenbf_v1(32768, 3, 0) GRANULARITY 1;
```

**设计说明**：
- 双重分区：按发布日期月份和股票代码分区
- 使用FixedString存储SHA256哈希
- 为常用查询字段创建跳数索引

#### 3. ANN_CHUNKS（公告切块表）

```sql
CREATE TABLE ann_chunks (
    chunk_id String,
    doc_id String,
    text String,
    page_no UInt16,
    bbox Array(Float32),
    table_id Nullable(String),
    chunk_type Enum8('paragraph' = 1, 'table' = 2, 'title' = 3),
    created_at DateTime DEFAULT now()
) ENGINE = MergeTree()
PARTITION BY substring(doc_id, 1, 6)  -- 按doc_id前6位分区
ORDER BY (doc_id, chunk_id)
PRIMARY KEY (doc_id, chunk_id)
SETTINGS index_granularity = 8192;

-- 全文搜索索引
CREATE INDEX idx_text ON ann_chunks (text) TYPE tokenbf_v1(32768, 3, 0) GRANULARITY 1;
```

**设计说明**：
- 按文档ID前缀分区，平衡分区大小
- bbox使用Array(Float32)存储坐标
- chunk_type使用Enum提升性能
- 为文本内容创建全文搜索索引

#### 4. ANN_FACTS（结构化事实表）

```sql
CREATE TABLE ann_facts (
    fact_id String,
    doc_id String,
    event_type String,
    payload String,  -- JSON字符串
    extractor_version String,
    confidence Float32,
    source Enum8('csv_init' = 1, 'pdf_regex' = 2, 'pdf_llm' = 3),
    created_at DateTime DEFAULT now(),
    updated_at DateTime DEFAULT now()
) ENGINE = MergeTree()
PARTITION BY substring(doc_id, 1, 6)
ORDER BY (doc_id, event_type, fact_id)
PRIMARY KEY fact_id
SETTINGS index_granularity = 8192;

-- 创建视图用于JSON解析
CREATE VIEW ann_facts_parsed AS
SELECT 
    fact_id,
    doc_id,
    event_type,
    JSONExtractString(payload, 'amount') as amount,
    JSONExtractString(payload, 'date') as date,
    JSONExtractString(payload, 'price') as price,
    confidence,
    source,
    created_at
FROM ann_facts;
```

**设计说明**：
- payload存储为JSON字符串，通过视图解析
- source使用Enum提升查询性能
- 创建解析视图便于业务查询

#### 5. ANN_SPANS（字段定位表）

```sql
CREATE TABLE ann_spans (
    span_id String,
    doc_id String,
    field_name String,
    field_value String,
    unit Nullable(String),
    page_no UInt16,
    bbox Array(Float32),
    anchor_text String,
    method Enum8('csv_init' = 1, 'regex' = 2, 'llm' = 3),
    confidence Float32,
    created_at DateTime DEFAULT now()
) ENGINE = MergeTree()
PARTITION BY substring(doc_id, 1, 6)
ORDER BY (doc_id, field_name, span_id)
PRIMARY KEY span_id
SETTINGS index_granularity = 8192;
```

### 业务数据表设计

#### 6. RIGHTS_ISSUE（供股数据表）

```sql
CREATE TABLE rights_issue (
    stock_code String,
    company_name String,
    publish_date Date,
    rights_price_hkd Decimal(10, 4),
    rights_ratio String,
    current_price Decimal(10, 4),
    stock_adjustment String,
    underwriter String,
    ex_rights_date Nullable(Date),
    rights_trading_start Nullable(Date),
    rights_trading_end Nullable(Date),
    final_payment_date Nullable(Date),
    result_announcement String,
    allotment_date Nullable(Date),
    status String,
    created_at DateTime DEFAULT now()
) ENGINE = MergeTree()
PARTITION BY toYYYYMM(publish_date)
ORDER BY (stock_code, publish_date)
SETTINGS index_granularity = 8192;
```

#### 7. PLACEMENT（配股数据表）

```sql
CREATE TABLE placement (
    stock_code String,
    company_name String,
    publish_date Date,
    placing_price_hkd Decimal(10, 4),
    new_shares_ratio Decimal(10, 6),
    current_price_premium Decimal(10, 4),
    placement_agent String,
    authorization_method String,
    placement_method String,
    completion_date Nullable(Date),
    status String,
    gross_proceeds_hkd Decimal(15, 2),
    shares_issued UInt64,
    underwriter String,
    ex_rights_date Nullable(Date),
    created_at DateTime DEFAULT now()
) ENGINE = MergeTree()
PARTITION BY toYYYYMM(publish_date)
ORDER BY (stock_code, publish_date)
SETTINGS index_granularity = 8192;
```

#### 8. BUYBACK（回购数据表）

```sql
CREATE TABLE buyback (
    stock_code String,
    company_name String,
    publish_date Date,
    buyback_shares UInt64,
    buyback_amount Decimal(15, 2),
    max_price_hkd Decimal(10, 4),
    min_price_hkd Decimal(10, 4),
    current_price Decimal(10, 4),
    buyback_shares_ytd UInt64,
    buyback_percentage_ytd Decimal(5, 2),
    created_at DateTime DEFAULT now()
) ENGINE = MergeTree()
PARTITION BY toYYYYMM(publish_date)
ORDER BY (stock_code, publish_date)
SETTINGS index_granularity = 8192;
```

#### 9. IPO（IPO数据表）

```sql
CREATE TABLE ipo (
    stock_code String,
    company_name String,
    publish_date Date,
    ipo_price_hkd Decimal(10, 4),
    funds_raised_hkd Decimal(15, 2),
    expense_ratio Decimal(5, 2),
    net_assets Decimal(15, 2),
    market_cap Decimal(18, 2),
    placement_ratio Decimal(5, 2),
    industry String,
    sponsor String,
    underwriter String,
    listing_type String,
    lockup_expiry Nullable(Date),
    prospectus_url String,
    ipo_result String,
    created_at DateTime DEFAULT now()
) ENGINE = MergeTree()
PARTITION BY toYYYYMM(publish_date)
ORDER BY (stock_code, publish_date)
SETTINGS index_granularity = 8192;
```

### 数据字典表

#### 10. STOCK_INFO（股票信息表）

```sql
CREATE TABLE stock_info (
    stock_code String,
    company_name String,
    industry String,
    sector String,
    listing_date Date,
    market_cap Decimal(18, 2),
    shares_outstanding UInt64,
    updated_at DateTime DEFAULT now()
) ENGINE = ReplacingMergeTree(updated_at)
ORDER BY stock_code
SETTINGS index_granularity = 8192;
```

### 物化视图设计

#### 1. 股票事件汇总视图

```sql
CREATE MATERIALIZED VIEW mv_stock_events
ENGINE = SummingMergeTree()
PARTITION BY toYYYYMM(event_date)
ORDER BY (stock_code, event_type, event_date)
AS SELECT
    stock_code,
    'rights_issue' as event_type,
    publish_date as event_date,
    count() as event_count,
    sum(rights_price_hkd) as total_amount
FROM rights_issue
GROUP BY stock_code, publish_date

UNION ALL

SELECT
    stock_code,
    'placement' as event_type,
    publish_date as event_date,
    count() as event_count,
    sum(gross_proceeds_hkd) as total_amount
FROM placement
GROUP BY stock_code, publish_date

UNION ALL

SELECT
    stock_code,
    'buyback' as event_type,
    publish_date as event_date,
    count() as event_count,
    sum(buyback_amount) as total_amount
FROM buyback
GROUP BY stock_code, publish_date;
```

### 优化配置

#### 1. 集群配置

```xml
<!-- config.xml -->
<remote_servers>
    <hkex_cluster>
        <shard>
            <replica>
                <host>clickhouse-1</host>
                <port>9000</port>
            </replica>
            <replica>
                <host>clickhouse-2</host>
                <port>9000</port>
            </replica>
        </shard>
        <shard>
            <replica>
                <host>clickhouse-3</host>
                <port>9000</port>
            </replica>
            <replica>
                <host>clickhouse-4</host>
                <port>9000</port>
            </replica>
        </shard>
    </hkex_cluster>
</remote_servers>
```

#### 2. 内存优化

```xml
<!-- users.xml -->
<profiles>
    <hkex_profile>
        <max_memory_usage>10000000000</max_memory_usage>
        <use_uncompressed_cache>1</use_uncompressed_cache>
        <load_balancing>random</load_balancing>
        <max_execution_time>300</max_execution_time>
    </hkex_profile>
</profiles>
```

### 数据迁移策略

1. **创建临时表**：先创建临时表结构
2. **数据导入**：批量导入现有SQLite数据
3. **数据验证**：验证数据完整性和一致性
4. **表切换**：原子性切换到新表
5. **清理工作**：删除临时表和旧数据 