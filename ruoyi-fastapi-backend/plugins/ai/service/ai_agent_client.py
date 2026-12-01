"""HTTP and SSE client for the AgentScope sidecar."""
from http import HTTPStatus

import httpx
from fastapi import HTTPException

from plugins.ai.config import AiServiceSettings, ai_service_settings


def user_identity(user_id: int | str) -> str:
    """Encode a RuoYi user id as an AgentScope viewer identity."""
    return f'ruoyi:u{user_id}'


def platform_identity(settings: AiServiceSettings | None = None) -> str:
    """Return the shared control-plane identity used for model sync."""
    return (settings or ai_service_settings).platform_owner_id


class AiAgentClient:
    """Minimal async client around the AgentScope service."""

    def __init__(
        self,
        settings: AiServiceSettings | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.settings = settings or ai_service_settings
        self._transport = transport

    def _token(self) -> str:
        token = self.settings.internal_token.get_secret_value()
        if not token:
            raise HTTPException(
                status_code=503,
                detail='AI 服务未配置：缺少 AI_SERVICE_INTERNAL_TOKEN',
            )
        return token

    def _headers(self, user_id: str, accept: str = 'application/json', *, content_type: str | None = 'application/json') -> dict[str, str]:
        headers = {
            'X-Internal-Token': self._token(),
            'X-User-ID': user_id,
            'Accept': accept,
        }
        if content_type:
            headers['Content-Type'] = content_type
        return headers

    def _new_client(self, timeout: httpx.Timeout) -> httpx.AsyncClient:
        return httpx.AsyncClient(base_url=self.settings.base_url, timeout=timeout, transport=self._transport)

    @staticmethod
    def _extract_detail(response: httpx.Response) -> str | list | dict | None:
        try:
            payload = response.json()
            return payload.get('detail') if isinstance(payload, dict) else payload
        except ValueError:
            return response.text or None

    @classmethod
    def _upstream_detail(cls, status_code: int, response: httpx.Response) -> str:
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
        params: dict | None = None,
        json: dict | None = None,
    ) -> dict | list | None:
        """Call a JSON endpoint on the sidecar."""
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
        return response.json()

    async def request_multipart(
        self,
        method: str,
        path: str,
        *,
        user_id: str,
        params: dict | None = None,
        data: dict | None = None,
        files: list[tuple[str, tuple[str, bytes, str]]] | None = None,
    ) -> dict | list | None:
        """Call a multipart/form-data endpoint on the sidecar."""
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
        return response.json()

    async def open_stream(
        self,
        *,
        user_id: str,
        session_id: str,
        agent_id: str,
        after: str | None = None,
    ) -> tuple[httpx.AsyncClient, httpx.Response]:
        """Open the sidecar SSE stream and return the owning client/response."""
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
        payload: dict,
    ) -> tuple[httpx.AsyncClient, httpx.Response]:
        """Open a streaming chat-model completion SSE stream on the sidecar."""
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
