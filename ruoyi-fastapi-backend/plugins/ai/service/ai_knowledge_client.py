"""Async HTTP client for the external Knowledge Base (agentProject / RAGFlow) service."""
from http import HTTPStatus
from typing import Any

import httpx
from fastapi import HTTPException

from plugins.ai.config import KbServiceSettings, get_kb_service_settings


class AiKnowledgeClient:
    """Thin async proxy client talking to ``KB_SERVICE_BASE_URL`` from root ``.env``."""

    def __init__(
        self,
        settings: KbServiceSettings | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._explicit_settings = settings
        self._transport = transport

    @property
    def settings(self) -> KbServiceSettings:
        return self._explicit_settings or get_kb_service_settings()

    def _base_url(self) -> str:
        url = (self.settings.base_url or '').strip().rstrip('/')
        if not url:
            raise HTTPException(
                status_code=503,
                detail='知识库服务未配置：请在项目根目录 .env 中设置 KB_SERVICE_BASE_URL',
            )
        return url

    @staticmethod
    def _headers(*, content_type: str | None = 'application/json') -> dict[str, str]:
        headers = {
            'Accept': 'application/json',
            'ngrok-skip-browser-warning': 'true',
        }
        if content_type:
            headers['Content-Type'] = content_type
        return headers

    def _new_client(self, timeout: httpx.Timeout) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=self._base_url(),
            timeout=timeout,
            transport=self._transport,
            follow_redirects=True,
        )

    @staticmethod
    def _extract_error_message(payload: Any) -> str | None:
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
                return detail.strip()

            for key in ('message', 'msg', 'error'):
                val = payload.get(key)
                if isinstance(val, str) and val.strip():
                    return val.strip()
        elif isinstance(payload, str) and payload.strip():
            return payload.strip()
        return None

    @classmethod
    def _parse_json_or_raise(cls, response: httpx.Response) -> Any:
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

        status_code = (
            503
            if response.status_code >= HTTPStatus.INTERNAL_SERVER_ERROR
            else response.status_code
        )
        raise HTTPException(
            status_code=status_code,
            detail=(message or f'知识库服务请求失败（HTTP {response.status_code}）')[:300],
        )

    @classmethod
    def _unwrap_envelope(cls, payload: Any) -> Any:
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
        """Send a JSON request to the upstream Knowledge Base service."""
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
        """Upload a single file using multipart/form-data to the upstream Knowledge Base service."""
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
