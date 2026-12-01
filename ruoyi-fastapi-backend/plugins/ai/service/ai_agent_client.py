from http import HTTPStatus
from typing import Any

import httpx
from fastapi import HTTPException

from plugins.ai.config import AiServiceSettings, ai_service_settings


def user_identity(user_id: int | str) -> str:
    """
    将 RuoYi 用户 ID 编码为 AgentScope 的访问者身份标识。

    :param user_id: RuoYi 用户 ID
    :return: 编码后的访问者身份标识
    """
    return f'ruoyi:u{user_id}'


def platform_identity(settings: AiServiceSettings | None = None) -> str:
    """
    返回模型同步使用的共享控制面身份标识。

    :param settings: AI 服务配置，为空时使用全局配置
    :return: 共享控制面身份标识
    """
    return (settings or ai_service_settings).platform_owner_id


class AiAgentClient:
    """
    AgentScope 独立服务的精简异步客户端，封装 HTTP 与 SSE 调用。

    :ivar settings: AI 服务配置
    :ivar _transport: 可选的自定义 HTTP 传输层，主要用于测试
    """

    def __init__(
        self,
        settings: AiServiceSettings | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        """
        使用可选的显式配置和传输层初始化客户端。

        :param settings: AI 服务配置，为空时使用全局配置
        :param transport: 可选的自定义 HTTP 传输层，主要用于测试
        """
        self.settings = settings or ai_service_settings
        self._transport = transport

    def _token(self) -> str:
        """
        读取内部令牌，未配置时视为服务不可用。

        :raises HTTPException: 未配置内部令牌时抛出 503 异常
        :return: 内部令牌明文
        """
        token = self.settings.internal_token.get_secret_value()
        if not token:
            raise HTTPException(
                status_code=503,
                detail='AI 服务未配置：缺少 AI_SERVICE_INTERNAL_TOKEN',
            )
        return token

    def _headers(
        self, user_id: str, accept: str = 'application/json', *, content_type: str | None = 'application/json'
    ) -> dict[str, str]:
        """
        构造调用上游服务所需的请求头。

        :param user_id: 传递给上游的用户标识
        :param accept: 期望的响应内容类型
        :param content_type: 请求体内容类型，为 None 时不设置该请求头
        :return: 完整的请求头字典
        """
        headers = {
            'X-Internal-Token': self._token(),
            'X-User-ID': user_id,
            'Accept': accept,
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
        return httpx.AsyncClient(base_url=self.settings.base_url, timeout=timeout, transport=self._transport)

    @staticmethod
    def _extract_detail(response: httpx.Response) -> str | list[Any] | dict[str, Any] | None:
        """
        从上游错误响应中提取 detail 信息。

        :param response: 上游服务的响应
        :return: 响应中的 detail 内容，无法解析时返回响应文本或 None
        """
        try:
            payload = response.json()
            detail: str | list[Any] | dict[str, Any] | None = (
                payload.get('detail') if isinstance(payload, dict) else payload
            )
            return detail
        except ValueError:
            return response.text or None

    @classmethod
    def _upstream_detail(cls, status_code: int, response: httpx.Response) -> str:
        """
        按上游状态码生成面向用户的错误说明。

        :param status_code: 上游响应的 HTTP 状态码
        :param response: 上游服务的响应
        :return: 面向用户的错误说明文本
        """
        if status_code == HTTPStatus.UNAUTHORIZED:
            return 'AI 服务鉴权失败，请检查内部令牌配置'
        detail = cls._extract_detail(response)
        if status_code == HTTPStatus.FORBIDDEN:
            if isinstance(detail, str) and detail.strip():
                return detail[:300]
            return 'AI 服务安全策略拒绝了该操作'
        # 探测端点和 Hub 代理用 502/504 携带上游具体原因，直接透出。
        if status_code in (HTTPStatus.BAD_GATEWAY, HTTPStatus.GATEWAY_TIMEOUT) and detail:
            return str(detail)[:300]
        if status_code == HTTPStatus.UNPROCESSABLE_ENTITY:
            if isinstance(detail, str) and detail.strip():
                return f'AI 服务拒绝了请求参数：{detail[:240]}'
            return 'AI 服务拒绝了请求参数，请检查模型配置'
        if status_code == HTTPStatus.TOO_MANY_REQUESTS:
            return 'AI 服务繁忙，请稍后重试'
        if status_code >= HTTPStatus.INTERNAL_SERVER_ERROR:
            return 'AI 服务内部错误'
        if detail:
            return str(detail)[:300]
        return response.text[:300]

    @classmethod
    def _raise_for_upstream(cls, response: httpx.Response) -> None:
        """
        将上游错误响应转换为 HTTPException 抛出。

        :param response: 上游服务的错误响应
        :raises HTTPException: 始终抛出，携带映射后的状态码与错误说明
        """
        status_code = (
            503
            if response.status_code == HTTPStatus.UNAUTHORIZED
            or response.status_code >= HTTPStatus.INTERNAL_SERVER_ERROR
            else response.status_code
        )
        raise HTTPException(
            status_code=status_code,
            detail=cls._upstream_detail(response.status_code, response),
        )

    async def request(
        self,
        method: str,
        path: str,
        *,
        user_id: str,
        params: dict[str, Any] | None = None,
        json: dict[str, Any] | None = None,
    ) -> dict[str, Any] | list[Any] | None:
        """
        调用边车服务的 JSON 接口并返回解析后的响应体。

        :param method: HTTP 请求方法
        :param path: 接口路径
        :param user_id: 传递给上游的用户标识
        :param params: 可选的查询参数
        :param json: 可选的 JSON 请求体
        :raises HTTPException: 上游响应错误或网络异常时抛出
        :return: 解析后的响应体，无内容时返回 None
        """
        timeout = httpx.Timeout(
            connect=self.settings.connect_timeout,
            read=self.settings.request_timeout,
            write=self.settings.request_timeout,
            pool=self.settings.connect_timeout,
        )
        try:
            async with self._new_client(timeout) as client:
                response = await client.request(method, path, params=params, json=json, headers=self._headers(user_id))
        except HTTPException:
            raise
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=503, detail='AI 服务暂不可用') from exc

        if response.status_code == HTTPStatus.NO_CONTENT:
            return None
        if response.status_code >= HTTPStatus.BAD_REQUEST:
            self._raise_for_upstream(response)
        if not response.content:
            return None
        result: dict[str, Any] | list[Any] | None = response.json()
        return result

    async def request_multipart(
        self,
        method: str,
        path: str,
        *,
        user_id: str,
        params: dict[str, Any] | None = None,
        data: dict[str, Any] | None = None,
        files: list[tuple[str, tuple[str, bytes, str]]] | None = None,
    ) -> dict[str, Any] | list[Any] | None:
        """
        调用边车服务的 multipart/form-data 接口并返回解析后的响应体。

        :param method: HTTP 请求方法
        :param path: 接口路径
        :param user_id: 传递给上游的用户标识
        :param params: 可选的查询参数
        :param data: 可选的表单字段
        :param files: 可选的上传文件列表
        :raises HTTPException: 上游响应错误或网络异常时抛出
        :return: 解析后的响应体，无内容时返回 None
        """
        timeout = httpx.Timeout(
            connect=self.settings.connect_timeout,
            read=max(self.settings.request_timeout, 60.0),
            write=max(self.settings.request_timeout, 60.0),
            pool=self.settings.connect_timeout,
        )
        try:
            async with self._new_client(timeout) as client:
                response = await client.request(
                    method,
                    path,
                    params=params,
                    data=data,
                    files=files,
                    headers=self._headers(user_id, content_type=None),
                )
        except HTTPException:
            raise
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=503, detail='AI 服务暂不可用') from exc

        if response.status_code == HTTPStatus.NO_CONTENT:
            return None
        if response.status_code >= HTTPStatus.BAD_REQUEST:
            self._raise_for_upstream(response)
        if not response.content:
            return None
        result: dict[str, Any] | list[Any] | None = response.json()
        return result

    async def open_stream(
        self,
        *,
        user_id: str,
        session_id: str,
        agent_id: str,
        after: str | None = None,
    ) -> tuple[httpx.AsyncClient, httpx.Response]:
        """
        打开边车服务的会话 SSE 流并返回持有该流的客户端与响应。

        :param user_id: 传递给上游的用户标识
        :param session_id: 会话 ID
        :param agent_id: 智能体 ID
        :param after: 可选的事件续传起点
        :raises Exception: 建立连接失败时原样抛出，并关闭已创建的客户端
        :return: 持有流的异步客户端与响应组成的元组
        """
        timeout = httpx.Timeout(
            connect=self.settings.connect_timeout,
            read=None,
            write=self.settings.request_timeout,
            pool=self.settings.connect_timeout,
        )
        client = self._new_client(timeout)
        params = {'agent_id': agent_id}
        if after:
            params['after'] = after
        try:
            request = client.build_request(
                'GET',
                f'/sessions/{session_id}/stream',
                params=params,
                headers=self._headers(user_id, 'text/event-stream'),
            )
            response = await client.send(request, stream=True)
        except Exception:
            await client.aclose()
            raise

        if response.status_code >= HTTPStatus.BAD_REQUEST:
            await response.aread()
            try:
                self._raise_for_upstream(response)
            finally:
                await response.aclose()
                await client.aclose()
        return client, response

    async def open_model_stream(
        self,
        *,
        user_id: str,
        payload: dict[str, Any],
    ) -> tuple[httpx.AsyncClient, httpx.Response]:
        """
        在边车服务上打开流式对话模型补全的 SSE 流。

        :param user_id: 传递给上游的用户标识
        :param payload: 模型调用的请求负载
        :raises Exception: 建立连接失败时原样抛出，并关闭已创建的客户端
        :return: 持有流的异步客户端与响应组成的元组
        """
        timeout = httpx.Timeout(
            connect=self.settings.connect_timeout,
            read=None,
            write=self.settings.request_timeout,
            pool=self.settings.connect_timeout,
        )
        client = self._new_client(timeout)
        try:
            request = client.build_request(
                'POST',
                '/model/stream/',
                json=payload,
                headers=self._headers(user_id, 'text/event-stream'),
            )
            response = await client.send(request, stream=True)
        except Exception:
            await client.aclose()
            raise

        if response.status_code >= HTTPStatus.BAD_REQUEST:
            await response.aread()
            try:
                self._raise_for_upstream(response)
            finally:
                await response.aclose()
                await client.aclose()
        return client, response


ai_agent_client = AiAgentClient()
