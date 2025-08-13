"""
系统配置管理模块
支持从环境变量加载配置，提供默认值和验证
"""

from pydantic_settings import BaseSettings
from typing import Optional, List
import os
from pathlib import Path


class Settings(BaseSettings):
    """系统配置类"""
    
    # SiliconFlow API 配置
    siliconflow_api_key: str = "sk-lrancbwvohhxojnrgicnosvaaftbuhpkqffztqouigpftefr"
    siliconflow_api_base: str = "https://api.siliconflow.cn/v1"
    siliconflow_embedding_model: str = "Qwen/Qwen3-Embedding-8B"
    siliconflow_chat_model: str = "Qwen/Qwen2.5-72B-Instruct"
    
    # ClickHouse 配置
    clickhouse_host: str = "localhost"
    clickhouse_port: int = 9010
    clickhouse_database: str = "hkex_analysis"
    clickhouse_user: str = "default"
    clickhouse_password: str = ""
    
    # Milvus 配置
    milvus_host: str = "localhost"
    milvus_port: int = 19530
    milvus_user: Optional[str] = None
    milvus_password: Optional[str] = None
    
    # Redis 配置
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_password: Optional[str] = None
    redis_db: int = 0
    
    # API 配置
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_title: str = "HKEX Multi-Agent Analysis System"
    api_version: str = "2.0.0"
    
    # Agent 配置
    max_agent_iterations: int = 5
    agent_timeout: int = 120
    embedding_dimension: int = 4096
    
    # 向量集合配置
    pdf_embeddings_collection: str = "pdf_embeddings_v2"
    knowledge_base_collections: str = "rights_issue_kb,placement_kb,consolidation_kb,market_analysis_kb"
    
    # 监控配置
    enable_monitoring: bool = True
    metrics_port: int = 9090
    log_level: str = "INFO"
    
    # 数据路径配置
    pdf_data_path: str = "hkexannpdf"
    csv_data_path: str = "event_csv"
    
    class Config:
        env_file = ".env"
        case_sensitive = False
        
    @property
    def knowledge_base_collections_list(self) -> List[str]:
        """返回知识库集合名称列表"""
        return [name.strip() for name in self.knowledge_base_collections.split(",")]
    
    @property
    def pdf_data_full_path(self) -> Path:
        """返回PDF数据的完整路径"""
        return Path(self.pdf_data_path)
    
    @property
    def csv_data_full_path(self) -> Path:
        """返回CSV数据的完整路径"""
        return Path(self.csv_data_path)
    
    @property
    def clickhouse_url(self) -> str:
        """返回ClickHouse连接URL"""
        return f"clickhouse://{self.clickhouse_user}:{self.clickhouse_password}@{self.clickhouse_host}:{self.clickhouse_port}/{self.clickhouse_database}"
    
    @property
    def redis_url(self) -> str:
        """返回Redis连接URL"""
        auth = f":{self.redis_password}@" if self.redis_password else ""
        return f"redis://{auth}{self.redis_host}:{self.redis_port}/{self.redis_db}"


# 全局配置实例
settings = Settings()


def get_settings() -> Settings:
    """获取配置实例"""
    return settings


# 验证配置
def validate_settings():
    """验证配置有效性"""
    errors = []
    
    # 验证路径存在性
    if not settings.pdf_data_full_path.exists():
        errors.append(f"PDF数据路径不存在: {settings.pdf_data_full_path}")
    
    if not settings.csv_data_full_path.exists():
        errors.append(f"CSV数据路径不存在: {settings.csv_data_full_path}")
    
    # 验证API Key
    if not settings.siliconflow_api_key or settings.siliconflow_api_key == "your-api-key":
        errors.append("SiliconFlow API Key 未配置")
    
    # 验证向量维度
    if settings.embedding_dimension != 4096:
        errors.append("嵌入向量维度必须为4096")
    
    if errors:
        raise ValueError("配置验证失败:\n" + "\n".join(errors))
    
    return True


if __name__ == "__main__":
    # 测试配置加载
    try:
        validate_settings()
        print("✅ 配置验证通过")
        print(f"PDF数据路径: {settings.pdf_data_full_path}")
        print(f"CSV数据路径: {settings.csv_data_full_path}")
        print(f"ClickHouse URL: {settings.clickhouse_url}")
        print(f"知识库集合: {settings.knowledge_base_collections_list}")
    except Exception as e:
        print(f"❌ 配置验证失败: {e}")
