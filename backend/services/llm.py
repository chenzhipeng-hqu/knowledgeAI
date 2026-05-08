import base64
import logging
import anthropic
from openai import OpenAI
from backend.config import Settings

logger = logging.getLogger("knowledgeai.llm")

_VISION_TEST_IMAGE = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk"
    "YPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
)


def _split_system(messages: list[dict]) -> tuple[str, list[dict]]:
    """Extract system message for Anthropic API."""
    system = ""
    rest = []
    for m in messages:
        if m["role"] == "system" and not system:
            system = m["content"]
        else:
            rest.append(m)
    return system, rest


class LLMService:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._vision_supported: bool | None = None
        self._is_anthropic: bool = False
        self.client = self._build_client()

    def _resolve_api_type(self) -> str:
        t = self.settings.api_type
        if t != "auto":
            return t
        if "anthropic.com" in self.settings.api_base_url:
            return "anthropic"
        return "openai"

    def _build_client(self):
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
            if self._resolve_api_type() == "anthropic":
                self._is_anthropic = True
                return anthropic.Anthropic(
                    base_url=self.settings.api_base_url,
                    api_key=self.settings.api_key,
                )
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
            if self._is_anthropic:
                self.client.messages.create(
                    model=self._get_model(),
                    messages=[{
                        "role": "user",
                        "content": [
                            {"type": "text", "text": "reply ok"},
                            {
                                "type": "image",
                                "source": {
                                    "type": "base64",
                                    "media_type": "image/png",
                                    "data": _VISION_TEST_IMAGE,
                                },
                            },
                        ],
                    }],
                    max_tokens=5,
                )
            else:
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
            logger.info("视觉模型可用: %s", self._get_model())
        except Exception as e:
            self._vision_supported = False
            logger.info("视觉模型不可用: %s", e)
        return self._vision_supported

    def build_rag_prompt(self, question: str, context_chunks: list) -> str:
        lq = chr(0x300A)  # 《
        rq = chr(0x300B)  # 》
        parts = []
        for i, chunk in enumerate(context_chunks, 1):
            if isinstance(chunk, dict):
                parts.append("[{}] {}{}{}:\n{}".format(i, lq, chunk['title'], rq, chunk['content']))
            else:
                parts.append("[{}] {}".format(i, chunk))
        context = "\n\n---\n\n".join(parts)
        hint = "{}{}{}".format(lq, "文档名", rq)
        prompt = (
            "你是一个知识库助手，根据以下参考资料回答问题。\n"
            "回答时请注明引用自哪篇文档（如根据" + hint + "）。\n"
            "如果参考资料中没有相关信息，请说明你不确定。\n\n"
            "参考资料：\n" + context + "\n\n"
            "问题：" + question
        )
        return prompt

    def chat_stream(self, messages: list[dict]):
        logger.info("LLM 流式生成，消息数=%d，模型=%s", len(messages), self._get_model())
        if self._is_anthropic:
            system, msgs = _split_system(messages)
            with self.client.messages.stream(
                model=self._get_model(),
                system=system,
                messages=msgs,
                max_tokens=4096,
            ) as stream:
                for text in stream.text_stream:
                    yield text
        else:
            stream = self.client.chat.completions.create(
                model=self._get_model(),
                messages=messages,
                stream=True,
            )
            for chunk in stream:
                delta = chunk.choices[0].delta.content
                if delta:
                    yield delta

    def generate_tags(self, content: str) -> list[str]:
        logger.info("LLM 生成标签，内容长度=%d", len(content))
        try:
            if self._is_anthropic:
                response = self.client.messages.create(
                    model=self._get_model(),
                    messages=[{
                        "role": "user",
                        "content": (
                            f"为以下文本生成3-5个关键词标签，只返回标签列表，用逗号分隔，不要其他内容：\n\n{content[:2000]}"
                        )
                    }],
                    max_tokens=100,
                )
                tags_str = response.content[0].text.strip()
            else:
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
            tags = [t.strip() for t in tags_str.split(",") if t.strip()]
            logger.info("生成标签: %s", tags)
            return tags
        except Exception as e:
            logger.warning("标签生成失败: %s", e)
            return []

    def generate_folders(self, content: str) -> list[str]:
        try:
            prompt = (
                f'为以下文档推荐1-3个分类名称（如"技术文档"、"MCU参考"），'
                f"只返回分类名称列表，用逗号分隔，不要其他内容：\n\n{content[:2000]}"
            )
            if self._is_anthropic:
                response = self.client.messages.create(
                    model=self._get_model(),
                    messages=[{"role": "user", "content": prompt}],
                    max_tokens=100,
                )
                folders_str = response.content[0].text.strip()
            else:
                response = self.client.chat.completions.create(
                    model=self._get_model(),
                    messages=[{"role": "user", "content": prompt}],
                    max_tokens=100,
                )
                folders_str = response.choices[0].message.content.strip()
            return [f.strip() for f in folders_str.split(",") if f.strip()]
        except Exception:
            return []
