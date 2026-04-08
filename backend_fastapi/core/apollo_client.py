# -*- coding: utf-8 -*-
"""
Apollo 配置中心客户端
功能：通过 Apollo HTTP API 实现配置的同步加载与实时长轮询热更新，
      不依赖任何第三方 Apollo SDK，仅使用项目现有的 requests 库。

工作流程：
  1. 应用启动时，调用 fetch_configs() 同步拉取一次全量配置
  2. 注册配置变更回调后，调用 start() 在后台线程中启动长轮询
  3. Apollo 端配置发生变更时，长轮询接口立即返回，客户端重新拉取并触发回调

参数：
    无（通过实例化 ApolloConfigClient 使用）
返回：
    无
"""

import json
import logging
import threading
import time
from typing import Callable, Dict, List

import requests

logger = logging.getLogger(__name__)


class ApolloConfigClient:
    """
    Apollo 配置中心 HTTP 客户端
    参数：
        meta_server  (str): Apollo Config Service 地址，例如 http://127.0.0.1:8080
        app_id       (str): Apollo 应用 ID
        cluster      (str): 集群名称，默认 default
        namespace    (str): 命名空间，默认 application
        secret       (str): 访问密钥（若 Apollo 配置了命名空间访问限制）
    返回：
        ApolloConfigClient 实例
    """

    def __init__(
        self,
        meta_server: str,
        app_id: str,
        cluster: str = "default",
        namespace: str = "application",
        secret: str = "",
    ):
        self._meta_server = meta_server.rstrip("/")
        self._app_id = app_id
        self._cluster = cluster
        self._namespace = namespace
        self._secret = secret

        # 当前缓存的配置字典
        self._configs: Dict[str, str] = {}
        # Apollo 长轮询使用的 notificationId（-1 表示首次拉取）
        self._notification_id: int = -1
        # 停止标志
        self._stop_event = threading.Event()
        # 配置变更回调列表
        self._callbacks: List[Callable[[Dict[str, str]], None]] = []

    # ──────────────────────────────────────────────────────────
    # 内部辅助方法
    # ──────────────────────────────────────────────────────────

    def _build_url(self, path: str) -> str:
        """
        拼接完整请求 URL
        参数：
            path (str): 接口路径，例如 /configs/...
        返回：
            str: 完整 URL
        """
        return f"{self._meta_server}{path}"

    def _get_headers(self) -> Dict[str, str]:
        """
        构造请求头，若配置了访问密钥则加入 HMAC 签名
        参数：
            无
        返回：
            dict: HTTP 请求头字典
        """
        headers: Dict[str, str] = {"Content-Type": "application/json"}
        if self._secret:
            import base64
            import hashlib
            import hmac as hmac_lib

            timestamp = str(int(time.time() * 1000))
            path = f"/configs/{self._app_id}/{self._cluster}/{self._namespace}"
            string_to_sign = f"{timestamp}\n{path}"
            signature = base64.b64encode(
                hmac_lib.new(
                    self._secret.encode("utf-8"),
                    string_to_sign.encode("utf-8"),
                    hashlib.sha1,
                ).digest()
            ).decode("utf-8")
            headers["Authorization"] = f"Apollo {self._app_id}:{signature}"
            headers["Timestamp"] = timestamp
        return headers

    # ──────────────────────────────────────────────────────────
    # 公开接口
    # ──────────────────────────────────────────────────────────

    def fetch_configs(self, max_retries: int = 10, retry_interval: int = 6) -> bool:
        """
        同步拉取一次全量配置（阻塞调用，内置重试机制，应在应用启动时使用）
        参数：
            max_retries    (int): 最大重试次数，默认 10 次
            retry_interval (int): 每次重试间隔秒数，默认 6 秒
        返回：
            bool: 拉取成功返回 True，全部重试耗尽仍失败返回 False
        """
        url = self._build_url(
            f"/configs/{self._app_id}/{self._cluster}/{self._namespace}"
        )
        for attempt in range(1, max_retries + 1):
            try:
                resp = requests.get(url, headers=self._get_headers(), timeout=10)
                if resp.status_code == 200:
                    data = resp.json()
                    self._configs = data.get("configurations", {})
                    logger.info(
                        f"[Apollo] 配置拉取成功（第 {attempt} 次尝试），"
                        f"共 {len(self._configs)} 个配置项，命名空间：{self._namespace}"
                    )
                    return True
                elif resp.status_code == 304:
                    return True
                elif resp.status_code == 404:
                    # 应用/命名空间在 Apollo 中不存在，重试无意义，直接设置标记并返回
                    logger.error(
                        f"[Apollo] 应用未找到（HTTP 404），AppId={self._app_id}，"
                        f"Namespace={self._namespace}。"
                        "请在 Apollo Portal 中创建该应用并添加配置后重启服务。"
                    )
                    self._last_error = "NOT_FOUND"
                    return False
                else:
                    logger.warning(
                        f"[Apollo] 配置拉取失败（第 {attempt}/{max_retries} 次），"
                        f"HTTP 状态码：{resp.status_code}"
                    )
            except requests.exceptions.ConnectionError:
                logger.warning(
                    f"[Apollo] 连接失败（第 {attempt}/{max_retries} 次），"
                    f"Config Service 尚未就绪：{self._meta_server}"
                )
            except Exception as exc:
                logger.warning(f"[Apollo] 配置拉取异常（第 {attempt}/{max_retries} 次）：{exc}")

            if attempt < max_retries:
                logger.info(f"[Apollo] {retry_interval} 秒后重试...")
                time.sleep(retry_interval)

        logger.error(f"[Apollo] 已重试 {max_retries} 次，仍无法获取配置，放弃。")
        return False

    def get_last_error(self) -> str:
        """
        获取最近一次 fetch_configs 的错误类型标识
        参数：
            无
        返回：
            str: "NOT_FOUND" 表示 Apollo 中应用不存在；空字符串表示无错误或其他连接错误
        """
        return getattr(self, "_last_error", "")

    def get_value(self, key: str, default: str = "") -> str:
        """
        从缓存中读取单个配置项的值
        参数：
            key     (str): 配置项键名
            default (str): 键不存在时的默认值
        返回：
            str: 配置值
        """
        return self._configs.get(key, default)

    def get_all(self) -> Dict[str, str]:
        """
        获取当前全量配置的副本
        参数：
            无
        返回：
            dict: 全量配置字典
        """
        return dict(self._configs)

    def register_change_callback(
        self, callback: Callable[[Dict[str, str]], None]
    ) -> None:
        """
        注册配置变更回调函数（在 start() 之前调用）
        参数：
            callback (Callable): 当配置发生变化时调用，入参为最新全量配置字典
        返回：
            None
        """
        self._callbacks.append(callback)

    def start(self) -> None:
        """
        在守护线程中启动长轮询，实现配置热更新
        参数：
            无
        返回：
            None
        """
        thread = threading.Thread(
            target=self._long_poll_loop,
            name="apollo-long-poll",
            daemon=True,
        )
        thread.start()
        logger.info("[Apollo] 长轮询后台线程已启动，配置热更新就绪")

    def stop(self) -> None:
        """
        停止长轮询后台线程
        参数：
            无
        返回：
            None
        """
        self._stop_event.set()

    # ──────────────────────────────────────────────────────────
    # 内部长轮询循环
    # ──────────────────────────────────────────────────────────

    def _long_poll_loop(self) -> None:
        """
        Apollo 长轮询主循环
        调用 /notifications/v2 接口阻塞等待配置变更通知；
        收到变更通知后立即调用 fetch_configs() 重新拉取配置，并触发回调。
        参数：
            无
        返回：
            None
        """
        notifications_url = self._build_url("/notifications/v2")
        while not self._stop_event.is_set():
            try:
                params = {
                    "appId": self._app_id,
                    "cluster": self._cluster,
                    "notifications": json.dumps(
                        [
                            {
                                "namespaceName": self._namespace,
                                "notificationId": self._notification_id,
                            }
                        ]
                    ),
                }
                # 长轮询：Apollo 默认 60 秒超时返回，本端设 70 秒以留余量
                resp = requests.get(
                    notifications_url,
                    params=params,
                    headers=self._get_headers(),
                    timeout=70,
                )

                if resp.status_code == 200:
                    # 有配置变更，更新 notificationId
                    notifications = resp.json()
                    for notif in notifications:
                        if notif.get("namespaceName") == self._namespace:
                            self._notification_id = notif.get(
                                "notificationId", self._notification_id
                            )
                    # 重新拉取最新配置
                    if self.fetch_configs():
                        # 触发所有已注册回调
                        for cb in self._callbacks:
                            try:
                                cb(self._configs)
                            except Exception as cb_exc:
                                logger.warning(
                                    f"[Apollo] 配置变更回调执行异常：{cb_exc}"
                                )

                elif resp.status_code == 304:
                    # 超时未变更，继续下一轮
                    pass
                else:
                    logger.warning(
                        f"[Apollo] 长轮询返回异常状态码：{resp.status_code}，"
                        "5 秒后重试"
                    )
                    time.sleep(5)

            except requests.exceptions.Timeout:
                # 正常的 60 秒超时，立即开启下一轮轮询
                continue
            except requests.exceptions.ConnectionError:
                logger.warning("[Apollo] 长轮询连接断开，30 秒后重试")
                time.sleep(30)
            except Exception as exc:
                logger.warning(f"[Apollo] 长轮询异常，5 秒后重试：{exc}")
                time.sleep(5)
