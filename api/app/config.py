"""运行配置：路径、上传限制、会话与 AI 接入。

所有路径默认位于项目根目录 data/ 下，与代码发布目录、前端静态目录分离。
可用环境变量 XH_CONFIG 指向一个 JSON 文件覆盖默认值；测试用 XH_DATA_DIR 隔离。
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings:
    def __init__(self, overrides: dict[str, Any] | None = None) -> None:
        cfg: dict[str, Any] = {}
        cfg_path = os.environ.get("XH_CONFIG")
        if cfg_path:
            cfg = json.loads(Path(cfg_path).read_text(encoding="utf-8"))
        if overrides:
            cfg.update(overrides)

        self.data_dir = Path(cfg.get("data_dir") or os.environ.get("XH_DATA_DIR") or BASE_DIR / "data")
        self.db_path = self.data_dir / "xinghe.db"
        self.files_dir = self.data_dir / "files"      # 私有原件区（不公开）
        self.staging_dir = self.data_dir / "staging"  # 查重暂存区（不公开）
        self.backup_dir = self.data_dir / "backup"
        self.static_dir = Path(cfg.get("static_dir") or BASE_DIR / "web" / "dist")

        self.session_hours: int = int(cfg.get("session_hours", 12))
        self.upload_max_bytes: int = int(cfg.get("upload_max_bytes", 10 * 1024 * 1024))
        self.upload_expiry_hours: int = int(cfg.get("upload_expiry_hours", 24))
        self.page_size: int = int(cfg.get("page_size", 20))

        ai = cfg.get("analysis", {})
        # provider: "none"（未获授权，一律失败转人工）| "local"（内置规则分析，仅供演示与联调）| "deepseek"
        self.ai_provider: str = str(ai.get("provider", "none"))
        self.ai_total_timeout: float = float(ai.get("total_timeout_seconds", 60))
        self.ai_max_attempts: int = int(ai.get("max_attempts", 3))
        self.connect_timeout = float(ai.get("connect_timeout_seconds", 5))
        self.workers = int(ai.get("workers", 2))
        self.score_rule = ai.get("score_rule")
        self.allow_remote = ai.get("allow_remote") is True
        self.secure_cookie = cfg.get("secure_cookie", False)
        self.timezone = cfg.get("timezone", "Asia/Shanghai")
        self.ai_provider_label: str = str(ai.get("provider_label", "未配置"))
        # DeepSeek 接入：密钥仅来自本地配置文件，不进入代码库
        self.deepseek_api_key: str = str(ai.get("deepseek_api_key", ""))
        self.deepseek_base_url: str = str(ai.get("deepseek_base_url", "https://api.deepseek.com"))
        self.deepseek_model: str = str(ai.get("deepseek_model", "deepseek-chat"))

    def ensure_dirs(self) -> None:
        for p in (self.data_dir, self.files_dir, self.staging_dir, self.backup_dir):
            p.mkdir(parents=True, exist_ok=True)


settings = Settings()
