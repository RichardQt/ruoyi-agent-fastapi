from http import HTTPStatus
from typing import Any

import httpx
from fastapi import HTTPException

from plugins.ai.config import KbServiceSettings, get_kb_service_settings


class AiKnowledgeClient:
    """
    面向外部知识库服务（agentProject / RAGFlow）的轻量异步代理客户端，服务地址取自根目录 .env 中的 KB_SERVICE_BASE_URL。

    :ivar _explicit_settings: 显式传入的知识库服务配置，为空时回退到全局配置
    :ivar _transport: 可选的自定义 HTTP 传输层，主要用于测试
    """

    def __init__(
        self,
        settings: KbServiceSettings | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        """
        使用可选的显式配置和传输层初始化客户端。

        :param settings: 知识库服务配置，为空时使用全局配置
        :param transport: 可选的自定义 HTTP 传输层，主要用于测试
        """
        self._explicit_settings = settings
        self._transport = transport

    @property
    def settings(self) -> KbServiceSettings:
        """
        返回当前生效的知识库服务配置。

        :return: 显式传入的配置或全局配置
        """
        return self._explicit_settings or get_kb_service_settings()

    def _base_url(self) -> str:
        """
        读取规范化后的知识库服务基础地址。

        :raises HTTPException: 未配置服务地址时抛出 503 异常
        :return: 去掉尾部斜杠的基础地址
        """
        url = (self.settings.base_url or '').strip().rstrip('/')
        if not url:
            raise HTTPException(
                status_code=503,
                detail='知识库服务未配置：请在项目根目录 .env 中设置 KB_SERVICE_BASE_URL',
            )
        return url

    @staticmethod
    def _headers(*, content_type: str | None = 'application/json') -> dict[str, str]:
        """
        构造调用上游服务所需的请求头。

        :param content_type: 请求体内容类型，为 None 时不设置该请求头
        :return: 完整的请求头字典
        """
        headers = {
            'Accept': 'application/json',
            'ngrok-skip-browser-warning': 'true',
        }
        if content_type:
            headers['Content-Type'] = content_type
        return headers

    def _new_client(self, timeout: httpx.Timeout) -> httpx.AsyncClient:
        """
        按给定超时配置创建异步 HTTP 客户端。

        :param timeout: 连接、读写与连接池的超时配置
        :return: 配置好的异步 HTTP 客户端
        """
        return httpx.AsyncClient(
            base_url=self._base_url(),
            timeout=timeout,
            transport=self._transport,
            follow_redirects=True,
        )

    @staticmethod
    def _extract_error_message(payload: Any) -> str | None:
        """
        从上游响应负载中提取可展示的错误信息。

        :param payload: 上游响应解析后的负载
        :return: 提取出的错误信息，无法提取时返回 None
        """
        if isinstance(payload, dict):
            detail = payload.get('detail')
            if isinstance(detail, dict):
                msg = detail.get('message') or detail.get('msg')
                if msg:
                    return str(msg)
            elif isinstance(detail, list) and detail:
                parts = []
                for item in detail[:3]:
                    if isinstance(item, dict):
                        loc = '.'.join(str(p) for p in (item.get('loc') or []) if p != 'body')
                        msg = item.get('msg') or ''
                        parts.append(f'{loc}: {msg}' if loc else str(msg))
                    else:
                        parts.append(str(item))
                if parts:
                    return '; '.join(parts)
            elif isinstance(detail, str) and detail.strip():
                detail_text: str = detail
                return detail_text.strip()

            for key in ('message', 'msg', 'error'):
                val = payload.get(key)
                if isinstance(val, str) and val.strip():
                    val_text: str = val
                    return val_text.strip()
        elif isinstance(payload, str) and payload.strip():
            payload_text: str = payload
            return payload_text.strip()
        return None

    @classmethod
    def _parse_json_or_raise(cls, response: httpx.Response) -> Any:
        """
        解析上游响应的 JSON 内容，解析失败时抛出异常。

        :param response: 上游服务的响应
        :raises HTTPException: 响应不是合法 JSON 或返回 HTML 页面时抛出
        :return: 解析后的响应负载，无内容时返回 None
        """
        if not response.content:
            return None
        try:
            return response.json()
        except ValueError as exc:
            content_type = response.headers.get('content-type', '')
            if 'text/html' in content_type.lower():
                raise HTTPException(
                    status_code=503,
                    detail='知识库上游服务返回了 HTML 页面，请检查服务是否在线或 .env 中的 KB_SERVICE_BASE_URL 是否有效',
                ) from exc
            raise HTTPException(
                status_code=502,
                detail=f'知识库上游服务返回了无法解析的响应：{response.text[:200]}',
            ) from exc

    @classmethod
    def _raise_for_upstream(cls, response: httpx.Response) -> None:
        """
        将上游错误响应转换为 HTTPException 抛出。

        :param response: 上游服务的错误响应
        :raises HTTPException: 始终抛出，携带映射后的状态码与错误说明
        """
        message: str | None = None
        try:
            payload = response.json()
            message = cls._extract_error_message(payload)
        except ValueError:
            content_type = response.headers.get('content-type', '')
            if 'text/html' in content_type.lower():
                message = '知识库上游服务不可达或隧道已离线，请检查 .env 中的 KB_SERVICE_BASE_URL'
            else:
                message = (response.text or '').strip()[:300] or None

        if response.status_code in (HTTPStatus.NOT_IMPLEMENTED, HTTPStatus.BAD_GATEWAY):
            status_code = response.status_code
        elif response.status_code >= HTTPStatus.INTERNAL_SERVER_ERROR:
            status_code = 503
        else:
            status_code = response.status_code
        raise HTTPException(
            status_code=status_code,
            detail=(message or f'知识库服务请求失败（HTTP {response.status_code}）')[:300],
        )

    @classmethod
    def unwrap_envelope(cls, payload: Any) -> Any:
        """
        解包上游统一响应包装，返回其中的业务数据。

        :param payload: 上游响应解析后的负载
        :raises HTTPException: 包装内的业务错误码非成功时抛出
        :return: 包装中的业务数据或原始负载
        """
        return cls._unwrap_envelope(payload)

    @classmethod
    def _unwrap_envelope(cls, payload: Any) -> Any:
        """
        解包上游统一响应包装，返回其中的业务数据。

        :param payload: 上游响应解析后的负载
        :raises HTTPException: 包装内的业务错误码非成功时抛出
        :return: 包装中的业务数据或原始负载
        """
        if not isinstance(payload, dict):
            return payload
        if 'code' in payload:
            code = payload.get('code')
            if code not in (0, 200, None):
                message = cls._extract_error_message(payload) or f'知识库服务返回错误（code={code}）'
                raise HTTPException(status_code=400, detail=message[:300])
            return payload.get('data')
        return payload

    async def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: dict[str, Any] | None = None,
        unwrap: bool = True,
        timeout_seconds: float | None = None,
    ) -> Any:
        """
        向上游知识库服务发送 JSON 请求并返回处理后的响应负载。

        :param method: HTTP 请求方法
        :param path: 接口路径
        :param params: 可选的查询参数，空值会被过滤
        :param json: 可选的 JSON 请求体
        :param unwrap: 是否解包上游统一响应包装
        :param timeout_seconds: 可选的本次请求超时秒数，覆盖默认配置
        :raises HTTPException: 上游响应错误、超时或网络异常时抛出
        :return: 处理后的响应负载，无内容时返回 None
        """
        read_timeout = timeout_seconds or self.settings.request_timeout
        timeout = httpx.Timeout(
            connect=self.settings.connect_timeout,
            read=read_timeout,
            write=read_timeout,
            pool=self.settings.connect_timeout,
        )
        clean_params = {k: v for k, v in (params or {}).items() if v is not None and v != ''}
        try:
            async with self._new_client(timeout) as client:
                response = await client.request(
                    method,
                    path,
                    params=clean_params or None,
                    json=json,
                    headers=self._headers(),
                )
        except HTTPException:
            raise
        except httpx.TimeoutException as exc:
            raise HTTPException(status_code=504, detail='知识库上游服务响应超时，请稍后重试') from exc
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=503, detail='知识库上游服务暂不可用，请检查服务连接') from exc

        if response.status_code == HTTPStatus.NO_CONTENT:
            return None
        if response.status_code >= HTTPStatus.BAD_REQUEST:
            self._raise_for_upstream(response)
        payload = self._parse_json_or_raise(response)
        return self._unwrap_envelope(payload) if unwrap else payload

    async def upload_file(
        self,
        path: str,
        *,
        filename: str,
        content: bytes,
        content_type: str | None = None,
    ) -> Any:
        """
        以 multipart/form-data 形式向上游知识库服务上传单个文件。

        :param path: 接口路径
        :param filename: 上传文件名
        :param content: 文件二进制内容
        :param content_type: 可选的文件媒体类型，默认按二进制流上传
        :raises HTTPException: 上游响应错误、超时或网络异常时抛出
        :return: 解包后的响应负载
        """
        upload_timeout = max(self.settings.upload_timeout, self.settings.request_timeout)
        timeout = httpx.Timeout(
            connect=self.settings.connect_timeout,
            read=upload_timeout,
            write=upload_timeout,
            pool=self.settings.connect_timeout,
        )
        mime = content_type or 'application/octet-stream'
        try:
            async with self._new_client(timeout) as client:
                response = await client.post(
                    path,
                    files={'file': (filename, content, mime)},
                    headers=self._headers(content_type=None),
                )
        except HTTPException:
            raise
        except httpx.TimeoutException as exc:
            raise HTTPException(status_code=504, detail='文档上传超时，请重试或缩小文件体积') from exc
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=503, detail='知识库上游服务暂不可用，文档上传失败') from exc

        if response.status_code >= HTTPStatus.BAD_REQUEST:
            self._raise_for_upstream(response)
        payload = self._parse_json_or_raise(response)
        return self._unwrap_envelope(payload)


ai_knowledge_client = AiKnowledgeClient()
