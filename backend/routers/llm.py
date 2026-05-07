# backend/routers/llm.py
from fastapi import APIRouter
from pydantic import BaseModel
from openai import OpenAI


class LLMTestRequest(BaseModel):
    llm_mode: str
    ollama_base_url: str
    ollama_model: str
    lmstudio_base_url: str
    lmstudio_model: str
    api_base_url: str
    api_key: str
    api_model: str


def make_llm_router() -> APIRouter:
    router = APIRouter(prefix="/api/llm", tags=["llm"])

    @router.post("/test")
    async def test_llm(req: LLMTestRequest):
        try:
            if req.llm_mode == "ollama":
                client = OpenAI(
                    base_url=f"{req.ollama_base_url}/v1",
                    api_key="ollama",
                )
                model = req.ollama_model
            elif req.llm_mode == "lmstudio":
                client = OpenAI(
                    base_url=req.lmstudio_base_url,
                    api_key="lm-studio",
                )
                model = req.lmstudio_model
            elif req.llm_mode == "api":
                client = OpenAI(
                    base_url=req.api_base_url,
                    api_key=req.api_key,
                )
                model = req.api_model
            else:
                return {"ok": False, "error": f"unknown llm_mode: {req.llm_mode}"}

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
            return {"ok": True, "reply": reply}
        except Exception as e:
            error_msg = str(e)[:200]
            if req.api_key:
                error_msg = error_msg.replace(req.api_key, "[REDACTED]")
            return {"ok": False, "error": error_msg}

    return router
