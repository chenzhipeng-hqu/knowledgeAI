# backend/routers/llm.py
import logging
import anthropic
import httpx
from fastapi import APIRouter
from pydantic import BaseModel
from openai import OpenAI

logger = logging.getLogger("knowledgeai.llm_router")


class LLMTestRequest(BaseModel):
    llm_mode: str
    ollama_base_url: str
    ollama_model: str
    lmstudio_base_url: str
    lmstudio_model: str
    api_base_url: str
    api_key: str
    api_model: str
    api_type: str = "auto"


def _resolve_api_type(req: LLMTestRequest) -> str:
    if req.api_type != "auto":
        return req.api_type
    if "anthropic.com" in req.api_base_url:
        return "anthropic"
    return "openai"


def make_llm_router() -> APIRouter:
    router = APIRouter(prefix="/api/llm", tags=["llm"])

    @router.post("/test")
    async def test_llm(req: LLMTestRequest):
        logger.info("测试 LLM 连接: mode=%s", req.llm_mode)
        try:
            if req.llm_mode == "ollama":
                client = OpenAI(
                    base_url=f"{req.ollama_base_url}/v1",
                    api_key="ollama",
                )
                model = req.ollama_model
                response = client.chat.completions.create(
                    model=model,
                    messages=[{"role": "user", "content": "reply ok"}],
                    max_tokens=5,
                    timeout=10,
                )
                if not hasattr(response, "choices"):
                    preview = str(response)[:120]
                    raise ValueError(f"服务器返回了非 API 响应（可能是登录页或错误页）：{preview}")
                reply = response.choices[0].message.content.strip()
                return {"ok": True, "reply": reply, "detected_type": "openai"}

            elif req.llm_mode == "lmstudio":
                client = OpenAI(
                    base_url=req.lmstudio_base_url,
                    api_key="lm-studio",
                )
                model = req.lmstudio_model
                response = client.chat.completions.create(
                    model=model,
                    messages=[{"role": "user", "content": "reply ok"}],
                    max_tokens=5,
                    timeout=10,
                )
                if not hasattr(response, "choices"):
                    preview = str(response)[:120]
                    raise ValueError(f"服务器返回了非 API 响应（可能是登录页或错误页）：{preview}")
                reply = response.choices[0].message.content.strip()
                return {"ok": True, "reply": reply, "detected_type": "openai"}

            elif req.llm_mode == "api":
                resolved = _resolve_api_type(req)
                if resolved == "anthropic":
                    r = httpx.post(
                        f"{req.api_base_url.rstrip('/')}/v1/messages",
                        headers={
                            "x-api-key": req.api_key,
                            "anthropic-version": "2023-06-01",
                            "content-type": "application/json",
                        },
                        json={
                            "model": req.api_model,
                            "max_tokens": 10,
                            "stream": False,
                            "messages": [{"role": "user", "content": "reply ok"}],
                        },
                        timeout=15,
                    )
                    r.raise_for_status()
                    data = r.json()
                    reply = data["content"][0]["text"].strip()
                else:
                    client = OpenAI(
                        base_url=req.api_base_url,
                        api_key=req.api_key,
                    )
                    response = client.chat.completions.create(
                        model=req.api_model,
                        messages=[{"role": "user", "content": "reply ok"}],
                        max_tokens=5,
                        timeout=10,
                    )
                    if not hasattr(response, "choices"):
                        preview = str(response)[:120]
                        raise ValueError(f"服务器返回了非 API 响应（可能是登录页或错误页）：{preview}")
                    reply = response.choices[0].message.content.strip()
                return {"ok": True, "reply": reply, "detected_type": resolved}

            else:
                return {"ok": False, "error": f"unknown llm_mode: {req.llm_mode}"}

        except Exception as e:
            error_msg = str(e)[:200]
            logger.warning("LLM 连接测试失败: %s", error_msg)
            # JSON 解析失败通常意味着服务器返回了空响应或非 JSON 内容（如服务未启动）
            if "Expecting value" in error_msg or "JSONDecodeError" in error_msg:
                error_msg = "服务器返回了无效响应，请确认服务已启动且地址正确"
            elif "Connection refused" in error_msg or "ConnectError" in error_msg:
                error_msg = "连接被拒绝，请确认服务已启动"
            elif "timed out" in error_msg.lower() or "timeout" in error_msg.lower():
                error_msg = "连接超时，请检查服务地址是否正确"
            if req.api_key:
                error_msg = error_msg.replace(req.api_key, "[REDACTED]")
            return {"ok": False, "error": error_msg}

    return router
