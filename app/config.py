"""全局配置与路径管理。"""
from __future__ import annotations

import os
from pathlib import Path

# 项目根目录（course-kb/）
BASE_DIR = Path(__file__).resolve().parent.parent

# 数据目录
DATA_DIR = BASE_DIR / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
METADATA_DB = DATA_DIR / "meta.sqlite3"

# 向量库
VECTOR_DB_PATH = DATA_DIR / "vectors.seekdb"
VECTOR_DATABASE = "course_kb"
VECTOR_COLLECTION = "material_chunks"
VECTOR_DIM = 512

# BGE 模型（复用实验1下载的本地模型）
MODEL_PATH = Path.home() / "seekdb-labs" / "models" / "bge-small-zh-v1.5"

# 切块参数
CHUNK_SIZE = 400
CHUNK_OVERLAP = 80

# 检索参数
DEFAULT_TOP_K = 5
QUERY_INSTRUCTION = "为这个句子生成表示以用于检索相关文章："

# 上传限制
MAX_FILE_BYTES = 2 * 1024 * 1024  # 2 MB
ALLOWED_SUFFIXES = {".txt", ".md"}

# DeepSeek
DEEPSEEK_BASE_URL = "https://api.deepseek.com"
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-flash")


def ensure_dirs() -> None:
    """创建运行所需目录。"""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)