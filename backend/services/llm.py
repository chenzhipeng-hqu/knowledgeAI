import base64
from openai import OpenAI
from backend.config import Settings

_VISION_TEST_IMAGE = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk"
    "YPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
)


class LLMService:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._vision_supported: bool | None = None
        self.client = self._build_client()

    def _build_client(self) -> OpenAI:
        mode = self.settings.llm_mode
        if mode == "ollama":
            return OpenAI(
                base_url=f"{self.settings.ollama_base_url}/v1",
                api_key="ollama",
            )
        elif mode == "lmstudio":
            return OpenAI(
                base_url=self.settings.lmstudio_base_url,
                api_key="lm-studio",
            )
        else:  # api
            return OpenAI(
                base_url=self.settings.api_base_url,
                api_key=self.settings.api_key,
            )

    def _get_model(self) -> str:
        mode = self.settings.llm_mode
        if mode == "ollama":
            return self.settings.ollama_model
        elif mode == "lmstudio":
            return self.settings.lmstudio_model
        return self.settings.api_model

    def check_vision_support(self) -> bool:
        if self._vision_supported is not None:
            return self._vision_supported
        try:
            self.client.chat.completions.create(
                model=self._get_model(),
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "reply ok"},
                        {"type": "image_url", "image_url": {
                            "url": f"data:image/png;base64,{_VISION_TEST_IMAGE}"
                        }},
                    ]
                }],
                max_tokens=5,
                timeout=self.settings.vision_timeout,
            )
            self._vision_supported = True
        except Exception:
            self._vision_supported = False
        return self._vision_supported

    def build_rag_prompt(self, question: str, context_chunks: list[str]) -> str:
        context = "\n\n---\n\n".join(context_chunks)
        return (
            f"你是一个知识库助手，根据以下参考资料回答问题。\n"
            f"如果参考资料中没有相关信息，请说明你不确定。\n\n"
            f"参考资料：\n{context}\n\n"
            f"问题：{question}"
        )

    def chat_stream(self, messages: list[dict]):
        return self.client.chat.completions.create(
            model=self._get_model(),
            messages=messages,
            stream=True,
        )

    def generate_tags(self, content: str) -> list[str]:
        try:
            response = self.client.chat.completions.create(
                model=self._get_model(),
                messages=[{
                    "role": "user",
                    "content": (
                        f"为以下文本生成3-5个关键词标签，只返回标签列表，用逗号分隔，不要其他内容：\n\n{content[:2000]}"
                    )
                }],
                max_tokens=100,
            )
            tags_str = response.choices[0].message.content.strip()
            return [t.strip() for t in tags_str.split(",") if t.strip()]
        except Exception:
            return []
