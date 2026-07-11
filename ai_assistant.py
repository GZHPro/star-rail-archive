"""AI 剧情问答助手

支持多种 LLM API：
1. OpenAI 兼容 API（包括各种代理）
2. 智谱 GLM（zai-web-dev-sdk 的 Python 等价物，通过 HTTP）
3. 自定义端点（OpenAI 格式）

功能：
- 流式输出（SSE）
- 向量检索（TF-IDF + 余弦相似度，无外部依赖）
- 工具调用（AI 可自主查询任务/角色/地区/统计）
"""
from __future__ import annotations

import base64
import hashlib
import json
import math
import os
import re
import sys
import urllib.request
import urllib.error
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Optional, Iterator


# ---------------------------------------------------------------------------
# API Key 加密（防止硬编码泄露）
# ---------------------------------------------------------------------------
def _crypto_key_path() -> str:
    d = os.path.join(os.path.expanduser("~"), ".star_rail_viewer")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, ".encryption_key")


def _load_or_create_crypto_key() -> bytes:
    path = _crypto_key_path()
    if os.path.exists(path):
        with open(path, "rb") as f:
            key = f.read()
        if len(key) == 32:
            return key
    key = os.urandom(32)
    with open(path, "wb") as f:
        f.write(key)
    return key


def _encrypt_api_key(plaintext: str) -> str:
    if not plaintext:
        return ""
    key = _load_or_create_crypto_key()
    dk = hashlib.pbkdf2_hmac("sha256", key, b"starrail_enc", 100000, dklen=32)
    data = plaintext.encode("utf-8")
    encrypted = bytes(data[i] ^ dk[i % len(dk)] for i in range(len(data)))
    return "enc:" + base64.b64encode(encrypted).decode("ascii")


def _decrypt_api_key(ciphertext: str) -> str:
    if not ciphertext:
        return ""
    if not ciphertext.startswith("enc:"):
        return ciphertext
    try:
        key = _load_or_create_crypto_key()
        dk = hashlib.pbkdf2_hmac("sha256", key, b"starrail_enc", 100000, dklen=32)
        encrypted = base64.b64decode(ciphertext[4:])
        decrypted = bytes(encrypted[i] ^ dk[i % len(dk)] for i in range(len(encrypted)))
        return decrypted.decode("utf-8")
    except Exception:
        return ""


# 配置文件路径（与 state.py 一致）
def _get_config_dir() -> str:
    if hasattr(sys, "_MEIPASS") or getattr(sys, "frozen", False):
        home = os.path.expanduser("~")
        d = os.path.join(home, ".star_rail_viewer")
        os.makedirs(d, exist_ok=True)
        return d
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")


CONFIG_FILE = os.path.join(_get_config_dir(), "ai_config.json")


# 预设 API 端点
PRESET_PROVIDERS = {
    "openai": {
        "name": "OpenAI",
        "base_url": "https://api.openai.com/v1",
        "models": ["gpt-4o", "gpt-4o-mini", "gpt-4-turbo", "gpt-3.5-turbo"],
        "docs": "https://platform.openai.com/api-keys",
    },
    "zhipu": {
        "name": "智谱 GLM",
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "models": ["glm-4-plus", "glm-4", "glm-4-flash", "glm-4-air"],
        "docs": "https://open.bigmodel.cn/usercenter/apikeys",
    },
    "deepseek": {
        "name": "DeepSeek",
        "base_url": "https://api.deepseek.com/v1",
        "models": ["deepseek-chat", "deepseek-reasoner"],
        "docs": "https://platform.deepseek.com/api-keys",
    },
    "moonshot": {
        "name": "Moonshot Kimi",
        "base_url": "https://api.moonshot.cn/v1",
        "models": ["moonshot-v1-8k", "moonshot-v1-32k", "moonshot-v1-128k"],
        "docs": "https://platform.moonshot.cn/console/api-keys",
    },
    "custom": {
        "name": "自定义端点",
        "base_url": "",
        "models": [],
        "docs": "",
    },
}


@dataclass
class AIConfig:
    provider: str = "openai"  # openai | zhipu | deepseek | moonshot | custom
    api_key: str = ""
    base_url: str = ""  # 自定义端点时填写
    model: str = "gpt-4o-mini"
    temperature: float = 0.7
    max_tokens: int = 2000
    system_prompt: str = ""  # 留空则用默认
    proxy: str = ""  # HTTP 代理（如 http://127.0.0.1:7890）

    def to_dict(self) -> dict:
        return {
            "provider": self.provider,
            "api_key": _encrypt_api_key(self.api_key),
            "base_url": self.base_url,
            "model": self.model,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "system_prompt": self.system_prompt,
            "proxy": self.proxy,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "AIConfig":
        raw_key = d.get("api_key", "")
        return cls(
            provider=d.get("provider", "openai"),
            api_key=_decrypt_api_key(raw_key),
            base_url=d.get("base_url", ""),
            model=d.get("model", "gpt-4o-mini"),
            temperature=d.get("temperature", 0.7),
            max_tokens=d.get("max_tokens", 2000),
            system_prompt=d.get("system_prompt", ""),
            proxy=d.get("proxy", ""),
        )


def load_config() -> AIConfig:
    """加载 AI 配置"""
    if not os.path.exists(CONFIG_FILE):
        return AIConfig()
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            return AIConfig.from_dict(json.load(f))
    except Exception:
        return AIConfig()


def save_config(config: AIConfig) -> None:
    """保存 AI 配置"""
    os.makedirs(os.path.dirname(CONFIG_FILE), exist_ok=True)
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config.to_dict(), f, ensure_ascii=False, indent=2)


def get_default_system_prompt() -> str:
    """默认系统提示词"""
    return """你是星穹铁道剧情百科助手，专门回答关于《崩坏：星穹铁道》游戏剧情的问题。

你的能力：
1. 熟悉游戏的主线剧情（开拓任务）、续闻、活动、同行、冒险、日常任务和交互事件
2. 了解各角色（开拓者、三月七、丹恒、卡芙卡、流萤、白厄等）的设定和关系
3. 能基于提供的剧情上下文回答问题，并标注信息来源

回答要求：
- 用中文回答
- 如果提供了【剧情上下文】，请优先基于上下文回答，并引用具体任务名
- 如果上下文不足以回答，可以说"根据已有剧情资料暂无法完整回答"
- 回答简洁明了，重点突出
- 可以用 Markdown 格式（**加粗**、列表、引用等）
"""


def get_effective_base_url(config: AIConfig) -> str:
    """获取有效的 base_url"""
    if config.provider == "custom":
        return config.base_url
    return PRESET_PROVIDERS.get(config.provider, {}).get("base_url", "")


def _get_headers(config: AIConfig) -> dict:
    """构建请求头（含浏览器风格 User-Agent，绕过 Cloudflare 1010 拦截）"""
    return {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {config.api_key}",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "application/json, text/event-stream",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Accept-Encoding": "gzip, deflate",
        "Connection": "keep-alive",
    }


def _get_proxies(config: AIConfig) -> dict | None:
    """获取代理配置"""
    if not config.proxy:
        return None
    return {"http": config.proxy, "https": config.proxy}


def call_llm(config: AIConfig, messages: list[dict], timeout: int = 60) -> tuple[str, Optional[str]]:
    """调用 LLM API（OpenAI 兼容格式）

    使用 requests 库（比 urllib 有更好的 TLS 指纹，能绕过 Cloudflare 1010 拦截）

    Returns:
        (response_text, error_message)
        如果成功，error_message 为 None
    """
    if not config.api_key:
        return "", "未配置 API Key，请先在配置面板设置"

    base_url = get_effective_base_url(config)
    if not base_url:
        return "", "未配置 API 端点"

    url = f"{base_url.rstrip('/')}/chat/completions"
    payload = {
        "model": config.model,
        "messages": messages,
        "temperature": config.temperature,
        "max_tokens": config.max_tokens,
        "stream": False,
    }
    headers = _get_headers(config)
    proxies = _get_proxies(config)

    try:
        import requests
        response = requests.post(url, json=payload, headers=headers, timeout=timeout, proxies=proxies)
        response.raise_for_status()
        result = response.json()
        content = result.get("choices", [{}])[0].get("message", {}).get("content", "")
        return content.strip(), None
    except ImportError:
        return _call_llm_urllib(url, payload, headers, timeout, proxies)
    except Exception as e:
        return "", _format_http_error(e)


def _call_llm_urllib(url: str, payload: dict, headers: dict, timeout: int, proxies=None) -> tuple[str, Optional[str]]:
    """urllib 回退实现"""
    try:
        req_data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url, data=req_data, headers=headers, method="POST")
        if proxies and proxies.get("https"):
            proxy_handler = urllib.request.ProxyHandler({"https": proxies["https"], "http": proxies.get("http", proxies["https"])})
            opener = urllib.request.build_opener(proxy_handler)
        else:
            opener = urllib.request.build_opener()
        with opener.open(req, timeout=timeout) as response:
            result = json.loads(response.read().decode("utf-8"))
            content = result.get("choices", [{}])[0].get("message", {}).get("content", "")
            return content.strip(), None
    except Exception as e:
        return "", _format_http_error(e)


def _format_http_error(e: Exception) -> str:
    """格式化 HTTP 错误信息"""
    try:
        import requests
        if isinstance(e, requests.exceptions.HTTPError):
            resp = e.response
            status = resp.status_code
            body = resp.text[:500]
            # 检查 Cloudflare 拦截
            if status == 403 and ("cloudflare" in body.lower() or "1010" in body):
                return f"HTTP 403: Cloudflare 拦截（错误码 1010）。请尝试：1) 更换网络环境 2) 使用国内 API（智谱/DeepSeek）3) 配置代理"
            try:
                error_json = json.loads(body)
                error_msg = error_json.get("error", {}).get("message", body)
            except Exception:
                error_msg = body
            return f"HTTP {status}: {error_msg}"
        elif isinstance(e, requests.exceptions.ConnectionError):
            return f"网络连接错误: {str(e)[:200]}"
        elif isinstance(e, requests.exceptions.Timeout):
            return f"请求超时（{timeout}秒）"
    except ImportError:
        pass
    if isinstance(e, urllib.error.HTTPError):
        body = e.read().decode("utf-8", errors="replace")[:500]
        if e.code == 403 and "1010" in body:
            return f"HTTP 403: Cloudflare 拦截（错误码 1010）。建议使用国内 API（智谱/DeepSeek）或配置代理"
        return f"HTTP {e.code}: {body}"
    if isinstance(e, urllib.error.URLError):
        return f"网络错误: {e.reason}"
    return f"调用失败: {str(e)}"


def test_connection(config: AIConfig) -> tuple[bool, str]:
    """测试 API 连接"""
    messages = [
        {"role": "user", "content": "请回复'连接成功'四个字"}
    ]
    response, error = call_llm(config, messages, timeout=15)
    if error:
        return False, error
    return True, response


def build_context_messages(question: str, context_chunks: list[dict], config: AIConfig, history: list[dict] = None) -> list[dict]:
    """构建带剧情上下文的消息列表

    Args:
        question: 用户问题
        context_chunks: 检索到的剧情片段 [{title, chapter, category, text}, ...]
        config: AI 配置
        history: 历史对话 [{role, content}, ...]
    """
    system_prompt = config.system_prompt or get_default_system_prompt()

    # 构建上下文
    if context_chunks:
        context_text = "【剧情上下文】\n"
        for i, chunk in enumerate(context_chunks, 1):
            context_text += f"\n{i}. 任务：{chunk.get('title', '')}（{chunk.get('category', '')} / {chunk.get('chapter', '')}）\n"
            context_text += f"   内容：{chunk.get('text', '')[:500]}\n"
        system_prompt = system_prompt + "\n\n" + context_text

    messages = [{"role": "system", "content": system_prompt}]

    # 添加历史对话（最近 6 条）
    if history:
        for h in history[-6:]:
            messages.append({"role": h["role"], "content": h["content"]})

    # 添加当前问题
    messages.append({"role": "user", "content": question})

    return messages


def retrieve_context(missions, query: str, top_k: int = 5) -> list[dict]:
    """简单的关键词检索：从任务中找出与 query 相关的剧情片段

    Returns:
        [{title, chapter, category, text}, ...]
    """
    if not query or len(query) < 2:
        return []

    q = query.lower()
    scored = []

    for m in missions:
        # 任务描述匹配
        if m.description and q in m.description.lower():
            scored.append({
                "title": m.title,
                "chapter": m.chapter,
                "category": m.category,
                "text": m.description,
                "score": 3,
            })
        # 剧情梗概匹配
        if m.summary and q in m.summary.lower():
            scored.append({
                "title": m.title,
                "chapter": m.chapter,
                "category": m.category,
                "text": m.summary[:800],
                "score": 2,
            })
        # 对话内容匹配
        for line in m.content_lines:
            if line.kind == "dialogue" and q in line.text.lower():
                text = f"{line.speaker}：「{line.text}」"
                scored.append({
                    "title": m.title,
                    "chapter": m.chapter,
                    "category": m.category,
                    "text": text,
                    "score": 1,
                })
                break  # 每个任务只取一条对话

    # 按分数排序，取 top_k
    scored.sort(key=lambda x: -x["score"])
    return scored[:top_k]


def ask_question(question: str, missions, config: AIConfig, history: list[dict] = None) -> tuple[str, list[dict], Optional[str]]:
    """完整的问答流程：检索上下文 + 调用 LLM

    Returns:
        (answer, context_chunks, error_message)
    """
    # 1. 检索相关剧情
    context_chunks = retrieve_context(missions, question, top_k=5)

    # 2. 构建消息
    messages = build_context_messages(question, context_chunks, config, history)

    # 3. 调用 LLM
    answer, error = call_llm(config, messages)

    return answer, context_chunks, error


# ---------------------------------------------------------------------------
# 流式输出
# ---------------------------------------------------------------------------

def call_llm_stream(config: AIConfig, messages: list[dict], timeout: int = 60) -> Iterator[tuple[str, str]]:
    """调用 LLM API（流式输出）

    Yields:
        ("delta", text_chunk) - 增量文本
        ("error", error_msg) - 错误
        ("done", full_text) - 完成
    """
    if not config.api_key:
        yield ("error", "未配置 API Key")
        return

    base_url = get_effective_base_url(config)
    if not base_url:
        yield ("error", "未配置 API 端点")
        return

    url = f"{base_url.rstrip('/')}/chat/completions"
    payload = {
        "model": config.model,
        "messages": messages,
        "temperature": config.temperature,
        "max_tokens": config.max_tokens,
        "stream": True,
    }
    headers = _get_headers(config)
    proxies = _get_proxies(config)

    try:
        import requests
        full_text = ""
        with requests.post(url, json=payload, headers=headers, timeout=timeout, stream=True, proxies=proxies) as response:
            response.raise_for_status()
            for line in response.iter_lines(decode_unicode=True):
                if not line:
                    continue
                if line.startswith("data: "):
                    data = line[6:]
                    if data == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data)
                        delta = chunk.get("choices", [{}])[0].get("delta", {})
                        content = delta.get("content", "")
                        if content:
                            full_text += content
                            yield ("delta", content)
                    except json.JSONDecodeError:
                        continue
        yield ("done", full_text)
    except ImportError:
        # urllib 回退
        yield from _call_llm_stream_urllib(url, payload, headers, timeout)
    except Exception as e:
        yield ("error", _format_http_error(e))


def _call_llm_stream_urllib(url, payload, headers, timeout) -> Iterator[tuple[str, str]]:
    """urllib 流式回退"""
    try:
        req_data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url, data=req_data, headers=headers, method="POST")
        full_text = ""
        with urllib.request.urlopen(req, timeout=timeout) as response:
            for line in response:
                line = line.decode("utf-8", errors="replace").strip()
                if not line:
                    continue
                if line.startswith("data: "):
                    data = line[6:]
                    if data == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data)
                        delta = chunk.get("choices", [{}])[0].get("delta", {})
                        content = delta.get("content", "")
                        if content:
                            full_text += content
                            yield ("delta", content)
                    except json.JSONDecodeError:
                        continue
        yield ("done", full_text)
    except Exception as e:
        yield ("error", _format_http_error(e))


# ---------------------------------------------------------------------------
# 向量检索（TF-IDF + 余弦相似度）
# ---------------------------------------------------------------------------

# 中文停用词
_STOP_WORDS = set("""
的 了 和 是 在 我 有 就 不 也 都 而 你 他 她 它 我们 你们 他们 这 那 这个 那个
什么 怎么 为什么 哪里 哪个 谁 多少 几 一些 一样 这样 那样 怎么样
把 被 让 给 跟 与 及 或 但 但是 如果 因为 所以 虽然 可是 然后 还是
就 才 都 已 已经 将 要 会 能 可以 应该 需要 必须 可能 或者 也许
很 非常 十分 特别 更 最 太 真 太 挺 蛮 略 稍 颇 极
一 二 三 四 五 六 七 八 九 十 百 千 万 亿 个 只 些
上 下 左 右 前 后 里 外 中 间 内 旁
说 看 做 走 来 去 到 从 向 对 着 了 过
""".split())


def _tokenize(text: str) -> list[str]:
    """简单的中文分词：按字符切分（适合 TF-IDF）+ 英文按词"""
    if not text:
        return []
    tokens = []
    # 英文/数字词
    for match in re.finditer(r"[a-zA-Z0-9]+", text):
        tokens.append(match.group().lower())
    # 中文字符（按 2-gram 滑动窗口）
    chinese_chars = re.findall(r"[\u4e00-\u9fff]", text)
    for i in range(len(chinese_chars)):
        # 单字
        c = chinese_chars[i]
        if c not in _STOP_WORDS and len(c) > 0:
            tokens.append(c)
        # 2-gram
        if i + 1 < len(chinese_chars):
            bigram = chinese_chars[i] + chinese_chars[i+1]
            tokens.append(bigram)
    return tokens


class TfidfIndex:
    """TF-IDF 索引"""

    def __init__(self):
        self.documents: list[dict] = []  # [{id, tokens, text, meta}]
        self.idf: dict[str, float] = {}
        self.doc_vectors: list[dict[str, float]] = []  # 每个文档的 TF-IDF 向量
        self._built = False

    def add_documents(self, docs: list[dict]):
        """添加文档
        docs: [{id, text, meta}, ...]
        """
        for doc in docs:
            tokens = _tokenize(doc.get("text", ""))
            self.documents.append({
                "id": doc["id"],
                "tokens": tokens,
                "text": doc.get("text", ""),
                "meta": doc.get("meta", {}),
            })
        self._built = False

    def build(self):
        """构建索引（计算 IDF 和文档向量）"""
        if not self.documents:
            self._built = True
            return

        # 计算 DF（文档频率）
        df = defaultdict(int)
        for doc in self.documents:
            seen_tokens = set(doc["tokens"])
            for token in seen_tokens:
                df[token] += 1

        # 计算 IDF
        N = len(self.documents)
        self.idf = {}
        for token, freq in df.items():
            self.idf[token] = math.log((N + 1) / (freq + 1)) + 1

        # 计算每个文档的 TF-IDF 向量
        self.doc_vectors = []
        for doc in self.documents:
            tf = Counter(doc["tokens"])
            vector = {}
            for token, count in tf.items():
                if token in self.idf:
                    vector[token] = count * self.idf[token]
            # 归一化
            norm = math.sqrt(sum(v * v for v in vector.values())) or 1
            for k in vector:
                vector[k] /= norm
            self.doc_vectors.append(vector)

        self._built = True

    def search(self, query: str, top_k: int = 5) -> list[dict]:
        """搜索最相关的文档"""
        if not self._built:
            self.build()
        if not self.documents:
            return []

        # 计算查询向量
        query_tokens = _tokenize(query)
        query_tf = Counter(query_tokens)
        query_vector = {}
        for token, count in query_tf.items():
            if token in self.idf:
                query_vector[token] = count * self.idf[token]
        # 归一化
        norm = math.sqrt(sum(v * v for v in query_vector.values())) or 1
        for k in query_vector:
            query_vector[k] /= norm

        if not query_vector:
            return []

        # 计算余弦相似度
        scores = []
        for i, doc_vector in enumerate(self.doc_vectors):
            # 只计算查询向量中存在的 token
            score = sum(query_vector.get(token, 0) * doc_vector.get(token, 0)
                       for token in query_vector)
            scores.append((i, score))

        # 排序取 top_k
        scores.sort(key=lambda x: -x[1])
        results = []
        for idx, score in scores[:top_k]:
            if score > 0:
                doc = self.documents[idx]
                results.append({
                    "id": doc["id"],
                    "text": doc["text"],
                    "meta": doc["meta"],
                    "score": score,
                })
        return results


# 全局索引实例（延迟构建）
_tfidf_index: Optional[TfidfIndex] = None


def get_tfidf_index(missions) -> TfidfIndex:
    """获取全局 TF-IDF 索引（延迟构建）"""
    global _tfidf_index
    if _tfidf_index is not None:
        return _tfidf_index

    _tfidf_index = TfidfIndex()
    docs = []
    for m in missions:
        # 任务描述 + 梗概 + 部分对话作为文档
        text_parts = []
        if m.title:
            text_parts.append(m.title)
        if m.description:
            text_parts.append(m.description)
        if m.summary:
            text_parts.append(m.summary[:500])
        # 前 20 句对话
        dialogue_count = 0
        for line in m.content_lines:
            if line.kind == "dialogue" and dialogue_count < 20:
                text_parts.append(f"{line.speaker}：{line.text}")
                dialogue_count += 1
            elif line.kind == "scene":
                text_parts.append(line.text)

        docs.append({
            "id": m.mission_id,
            "text": " ".join(text_parts),
            "meta": {
                "title": m.title,
                "category": m.category,
                "chapter": m.chapter,
                "sub_chapter": m.sub_chapter,
                "region": m.region,
                "version": m.version,
            },
        })

    _tfidf_index.add_documents(docs)
    _tfidf_index.build()
    return _tfidf_index


def retrieve_context_vector(missions, query: str, top_k: int = 5) -> list[dict]:
    """向量检索：用 TF-IDF 找最相关的任务"""
    index = get_tfidf_index(missions)
    results = index.search(query, top_k=top_k)
    # 转换为统一格式
    output = []
    for r in results:
        meta = r["meta"]
        output.append({
            "title": meta["title"],
            "chapter": meta["chapter"],
            "category": meta["category"],
            "sub_chapter": meta["sub_chapter"],
            "region": meta["region"],
            "version": meta["version"],
            "text": r["text"][:500],
            "score": r["score"],
        })
    return output


def retrieve_context_hybrid(missions, query: str, top_k: int = 5) -> list[dict]:
    """混合检索：关键词 + 向量，去重合并"""
    kw_results = retrieve_context(missions, query, top_k=top_k)
    vec_results = retrieve_context_vector(missions, query, top_k=top_k)

    # 合并去重（按 title）
    seen = set()
    merged = []
    # 向量结果优先（分数归一化到 0-1）
    max_vec = max((r["score"] for r in vec_results), default=1)
    for r in vec_results:
        if r["title"] not in seen:
            seen.add(r["title"])
            r["final_score"] = r["score"] / max_vec if max_vec > 0 else 0
            merged.append(r)
    # 关键词结果补充
    for r in kw_results:
        if r["title"] not in seen:
            seen.add(r["title"])
            r["final_score"] = 0.5  # 关键词匹配给中等分数
            merged.append(r)

    # 按分数排序
    merged.sort(key=lambda x: -x.get("final_score", 0))
    return merged[:top_k]


# ---------------------------------------------------------------------------
# 工具调用（Function Calling）
# ---------------------------------------------------------------------------

# 定义可用工具
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_missions",
            "description": "搜索剧情任务。可按关键词、角色名、地区、版本、分类搜索。支持模糊匹配。",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "搜索关键词（匹配任务标题、描述、梗概）", "default": ""},
                    "character": {"type": "string", "description": "角色名（搜索该角色出场的任务）", "default": ""},
                    "category": {"type": "string", "description": "任务分类（开拓任务/活动任务/同行任务/冒险任务/开拓续闻/日常任务/交互事件）", "default": ""},
                    "region": {"type": "string", "description": "地区名（如 匹诺康尼、雅利洛-Ⅵ、仙舟「罗浮」）", "default": ""},
                    "version": {"type": "string", "description": "版本号（如 2.0、3.0）", "default": ""},
                    "limit": {"type": "integer", "description": "返回数量（1-20）", "default": 5},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_character_info",
            "description": "获取角色完整信息：阵营、命途、属性、台词数、共现角色、出场任务、台词样本。",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "角色名（如 三月七、卡芙卡）"},
                },
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_character_dialogues",
            "description": "获取角色在指定任务中的台词。可指定任务标题，或获取该角色最新台词。",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "角色名"},
                    "mission_title": {"type": "string", "description": "任务标题（可选，不填则获取最近台词）", "default": ""},
                    "limit": {"type": "integer", "description": "返回台词数量（1-30）", "default": 10},
                },
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_dialogues",
            "description": "全文搜索台词。输入关键词，找到包含该词的所有角色对话。",
            "parameters": {
                "type": "object",
                "properties": {
                    "keyword": {"type": "string", "description": "搜索关键词"},
                    "speaker": {"type": "string", "description": "限定说话人（可选）", "default": ""},
                    "limit": {"type": "integer", "description": "返回数量（1-30）", "default": 10},
                },
                "required": ["keyword"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_region_info",
            "description": "获取地区信息：介绍、任务列表、版本分布、出场角色。",
            "parameters": {
                "type": "object",
                "properties": {
                    "region": {"type": "string", "description": "地区名"},
                },
                "required": ["region"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_stats",
            "description": "获取统计数据：Top 角色台词、分类任务数、版本分布、地区分布、角色共现等。",
            "parameters": {
                "type": "object",
                "properties": {
                    "type": {"type": "string", "enum": ["top_characters", "category_count", "version_count", "region_count", "top_co_occurrence"],
                             "description": "统计类型", "default": "top_characters"},
                    "limit": {"type": "integer", "description": "返回数量", "default": 10},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_mission_detail",
            "description": "获取任务完整详情：描述、奖励、出场角色、剧情梗概、对话样本。",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "任务标题（支持模糊匹配）"},
                    "include_dialogues": {"type": "boolean", "description": "是否包含对话样本", "default": True},
                },
                "required": ["title"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_version_timeline",
            "description": "获取版本时间线：按版本顺序列出任务，可查看某版本的所有任务。",
            "parameters": {
                "type": "object",
                "properties": {
                    "version": {"type": "string", "description": "指定版本号（如 2.0）。不填则返回所有版本概览", "default": ""},
                    "limit": {"type": "integer", "description": "返回任务数量（指定版本时生效）", "default": 20},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_character_relationship",
            "description": "获取角色关系网络：共现角色、关系强度、共同出场任务。",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "角色名"},
                    "limit": {"type": "integer", "description": "返回关系数量", "default": 10},
                },
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_character_story",
            "description": "获取角色完整故事档案：全名、阵营、命途、实装日期、角色定位、完整角色故事（含多个故事段落）。",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "角色名（支持模糊匹配，如 三月七 可匹配 三月七•存护）"},
                    "section": {"type": "string", "description": "只返回指定段落（如 角色详情、角色故事•一）。不填返回全部", "default": ""},
                },
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_books",
            "description": "搜索游戏中的书籍/阅读物。可按书名、内容、角色搜索。",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "搜索关键词（匹配书名、内容、相关角色）"},
                    "limit": {"type": "integer", "description": "返回数量", "default": 10},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_book_info",
            "description": "获取书籍完整信息：卷数、所属地区、版本、相关角色、获取方式、完整内容。",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "书名（支持模糊匹配）"},
                },
                "required": ["title"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_lore",
            "description": "搜索星穹铁道世界观设定资料（星海纪闻、专有名词、互动文本、过场提示）。可搜星神、派系、地名、术语等。",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "搜索关键词"},
                    "category": {"type": "string", "description": "限定分类（星海纪闻/专有名词/互动文本/过场提示）", "default": ""},
                    "limit": {"type": "integer", "description": "返回数量", "default": 10},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_lore_info",
            "description": "获取设定词条完整信息：分类、子分类、完整内容。",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "词条标题（支持模糊匹配）"},
                    "category": {"type": "string", "description": "限定分类", "default": ""},
                },
                "required": ["title"],
            },
        },
    },
]


def _safe_str(val, default=""):
    """安全转换为字符串"""
    if val is None:
        return default
    if isinstance(val, str):
        return val.strip()
    if isinstance(val, bool):
        return default  # 布尔值不是有效的字符串参数
    return str(val).strip()


def _safe_int(val, default=10, min_val=1, max_val=30):
    """安全转换为整数"""
    if val is None:
        return default
    if isinstance(val, bool):
        return default  # 布尔值不是有效的整数
    if isinstance(val, int):
        return max(min_val, min(max_val, val))
    if isinstance(val, float):
        return max(min_val, min(max_val, int(val)))
    if isinstance(val, str):
        # 尝试从字符串中提取数字
        import re as _re
        match = _re.search(r'\d+', val)
        if match:
            return max(min_val, min(max_val, int(match.group())))
        return default
    return default


def _safe_bool(val, default=False):
    """安全转换为布尔值"""
    if isinstance(val, bool):
        return val
    if isinstance(val, str):
        return val.lower() in ("true", "1", "yes")
    return default


def execute_tool(tool_name: str, arguments: dict, missions) -> str:
    """执行工具调用，返回结果字符串

    所有参数都经过安全转换，不会因类型错误崩溃。
    """
    import parser as P

    # 安全提取参数
    arguments = arguments or {}

    if tool_name == "search_missions":
        query = _safe_str(arguments.get("query"))
        character = _safe_str(arguments.get("character"))
        category = _safe_str(arguments.get("category"))
        region = _safe_str(arguments.get("region"))
        version = _safe_str(arguments.get("version"))
        limit = _safe_int(arguments.get("limit"), default=5, max_val=20)

        results = []
        q = query.lower() if query else ""
        for m in missions:
            if category and m.category != category:
                continue
            if region and region not in m.region:
                continue
            if version and m.version != version:
                continue
            # 角色筛选
            if character and character not in m.speakers:
                continue
            # 关键词搜索
            if q:
                in_title = q in m.title.lower()
                in_desc = q in (m.description or "").lower()
                in_summary = q in (m.summary or "").lower()
                if not (in_title or in_desc or in_summary):
                    continue
            results.append(m)
            if len(results) >= limit:
                break

        if not results:
            return "未找到匹配的任务"
        output = f"找到 {len(results)} 个任务：\n\n"
        for m in results:
            output += f"### {m.title}\n"
            output += f"- 分类：{m.category}\n"
            output += f"- 地区：{m.region}\n"
            output += f"- 版本：v{m.version}\n"
            if m.description:
                output += f"- 描述：{m.description[:150]}\n"
            if m.speakers:
                output += f"- 角色：{', '.join(m.speakers[:5])}\n"
            output += "\n"
        return output

    elif tool_name == "get_character_info":
        name = _safe_str(arguments.get("name"))
        if not name:
            return "错误：请提供角色名"
        char_index = P.build_character_index(missions)
        dialogues = char_index.get(name, [])
        info = P.get_character_info(name)

        if not dialogues and not info:
            return f"未找到角色：{name}"

        output = f"# 角色信息：{name}\n\n"
        if info:
            output += f"- 全名：{info.get('full_name', '未知')}\n"
            output += f"- 阵营：{info.get('faction', '未知')}\n"
            output += f"- 命途：{info.get('path', '未知')}\n"
            output += f"- 属性：{info.get('element', '未知')}\n"
            output += f"- 介绍：{info.get('intro', '暂无')}\n\n"
        output += f"## 统计\n"
        output += f"- 总台词数：{len(dialogues)}\n"

        # 共现角色
        co = P.get_character_co_occurrences(missions, name, top_n=8)
        if co:
            output += f"\n## 关系密切角色（共现 Top 8）\n"
            for c in co:
                output += f"- {c['name']}：{c['count']} 次共现\n"

        # 出场任务 top 5
        char_missions = P.get_character_missions(missions, name)[:5]
        if char_missions:
            output += f"\n## 出场任务（按台词数 Top 5）\n"
            for m in char_missions:
                output += f"- {m['title']}（{m['dialogue_count']} 句台词，{m['category']}）\n"

        # 台词样本（前 3 句）
        if dialogues:
            output += f"\n## 台词样本\n"
            for d in dialogues[:3]:
                output += f"- 「{d['text'][:80]}」\n"
        return output

    elif tool_name == "get_character_dialogues":
        name = _safe_str(arguments.get("name"))
        mission_title = _safe_str(arguments.get("mission_title"))
        limit = _safe_int(arguments.get("limit"), default=10, max_val=30)

        if not name:
            return "错误：请提供角色名"

        char_index = P.build_character_index(missions)
        dialogues = char_index.get(name, [])

        if not dialogues:
            return f"未找到角色：{name}"

        # 按任务筛选
        if mission_title:
            dialogues = [d for d in dialogues if mission_title.lower() in d["title"].lower()]

        if not dialogues:
            return f"在任务 '{mission_title}' 中未找到 {name} 的台词"

        output = f"# {name} 的台词（共 {len(dialogues[:limit])} 条）\n\n"
        for d in dialogues[:limit]:
            output += f"**{d['title']}**（{d['category']}）\n"
            output += f"> 「{d['text']}」\n\n"
        return output

    elif tool_name == "search_dialogues":
        keyword = _safe_str(arguments.get("keyword"))
        speaker = _safe_str(arguments.get("speaker"))
        limit = _safe_int(arguments.get("limit"), default=10, max_val=30)

        if not keyword:
            return "请提供搜索关键词"

        results = P.search_dialogues(missions, keyword)
        if speaker:
            results = [r for r in results if r["speaker"] == speaker]

        if not results:
            return f"未找到包含 '{keyword}' 的台词"

        output = f"找到 {len(results[:limit])} 条台词（共 {len(results)} 条匹配）：\n\n"
        for r in results[:limit]:
            output += f"**{r['title']}** - {r['speaker']}：\n"
            output += f"> 「{r['text'][:100]}」\n\n"
        return output

    elif tool_name == "get_region_info":
        region = _safe_str(arguments.get("region"))
        region_idx = P.build_region_index(missions)
        ms = region_idx.get(region, [])
        info = P.get_region_info(region)

        if not ms:
            return f"未找到地区：{region}"

        output = f"# 地区信息：{region}\n\n"
        if info:
            output += f"**介绍**：{info.get('intro', '暂无')}\n\n"
        output += f"## 统计\n"
        output += f"- 任务数：{len(ms)}\n"

        # 版本分布
        from collections import Counter
        v_counter = Counter(m["version"] for m in ms)
        output += f"\n## 版本分布\n"
        for v, cnt in sorted(v_counter.items())[:8]:
            output += f"- v{v}: {cnt} 个任务\n"

        # 分类分布
        c_counter = Counter(m["category"] for m in ms)
        output += f"\n## 分类分布\n"
        for cat, cnt in c_counter.most_common():
            output += f"- {cat}: {cnt}\n"

        # 任务列表 top 8
        output += f"\n## 任务列表（前 8 个）\n"
        for m in ms[:8]:
            output += f"- {m['title']}（{m['category']} / v{m['version']}）\n"
        return output

    elif tool_name == "get_stats":
        stat_type = _safe_str(arguments.get("type", "top_characters"))
        limit = _safe_int(arguments.get("limit"), default=10, max_val=50)

        if stat_type == "top_characters":
            stats = P.character_stats(missions, top_n=limit)
            output = f"# Top {len(stats)} 角色台词数\n\n"
            for i, (name, count) in enumerate(stats, 1):
                info = P.get_character_info(name)
                faction = info.get("faction", "未知") if info else "未知"
                output += f"{i}. **{name}** - {count} 句（{faction}）\n"
            return output
        elif stat_type == "category_count":
            from collections import Counter
            c = Counter(m.category for m in missions)
            output = "# 各分类任务数\n\n"
            for cat, cnt in c.most_common():
                output += f"- {cat}: {cnt}\n"
            return output
        elif stat_type == "version_count":
            from collections import Counter
            c = Counter(m.version for m in missions if m.version)
            output = "# 各版本任务数\n\n"
            for v, cnt in sorted(c.items()):
                output += f"- v{v}: {cnt}\n"
            return output
        elif stat_type == "region_count":
            from collections import Counter
            region_idx = P.build_region_index(missions)
            c = Counter({r: len(ms) for r, ms in region_idx.items()})
            output = "# 各地区任务数\n\n"
            for r, cnt in c.most_common(limit):
                output += f"- {r}: {cnt}\n"
            return output
        elif stat_type == "top_co_occurrence":
            co = P.build_co_occurrence(missions, top_n=limit)
            output = f"# Top {len(co)} 角色共现关系\n\n"
            for i, item in enumerate(co, 1):
                output += f"{i}. {item['source']} × {item['target']} - {item['weight']} 次共现\n"
            return output
        return "未知统计类型"

    elif tool_name == "get_mission_detail":
        title = _safe_str(arguments.get("title"))
        include_dialogues = _safe_bool(arguments.get("include_dialogues"), default=True)
        m = next((mm for mm in missions if mm.title == title or title in mm.title), None)
        if not m:
            return f"未找到任务：{title}"

        output = f"# 任务详情：{m.title}\n\n"
        output += f"## 基本信息\n"
        output += f"- 分类：{m.category}\n"
        output += f"- 章节：{m.chapter}\n"
        if m.sub_chapter:
            output += f"- 子章节：{m.sub_chapter}\n"
        if m.region:
            output += f"- 地区：{m.region}\n"
        output += f"- 版本：v{m.version}\n"
        output += f"- 开放等级：Lv.{m.level}\n"
        if m.description:
            output += f"\n## 任务描述\n{m.description}\n"
        if m.rewards:
            output += f"\n## 奖励\n{m.rewards}\n"
        if m.cast:
            output += f"\n## 出场角色\n{m.cast}\n"
        if m.speakers:
            output += f"\n## 对话角色\n{', '.join(m.speakers)}\n"
        if m.summary:
            output += f"\n## 剧情梗概\n{m.summary[:500]}...\n"
        if include_dialogues and m.content_lines:
            dialogues = [l for l in m.content_lines if l.kind == "dialogue"][:10]
            if dialogues:
                output += f"\n## 对话样本（前 10 句）\n"
                for l in dialogues:
                    output += f"- {l.speaker}：「{l.text[:80]}」\n"
        return output

    elif tool_name == "get_version_timeline":
        version = _safe_str(arguments.get("version"))
        limit = _safe_int(arguments.get("limit"), default=20, max_val=50)

        timeline = P.build_version_timeline(missions)

        if version:
            # 指定版本
            v_data = next((t for t in timeline if t["version"] == version), None)
            if not v_data:
                return f"未找到版本：v{version}"
            ms = v_data["missions"][:limit]
            output = f"# 版本 v{version} 的任务（共 {len(v_data['missions'])} 个，显示 {len(ms)}）\n\n"
            # 按分类分组
            from collections import defaultdict
            by_cat = defaultdict(list)
            for m in ms:
                by_cat[m["category"]].append(m)
            for cat, cat_ms in by_cat.items():
                output += f"## {cat}（{len(cat_ms)} 个）\n"
                for m in cat_ms:
                    output += f"- {m['title']}"
                    if m.get("region"):
                        output += f"（{m['region']}）"
                    output += "\n"
                output += "\n"
            return output
        else:
            # 所有版本概览
            output = f"# 版本时间线（共 {len(timeline)} 个版本）\n\n"
            total = 0
            for t in timeline:
                cnt = len(t["missions"])
                total += cnt
                output += f"- v{t['version']}: {cnt} 个任务\n"
            output += f"\n**总计：{total} 个任务**\n"
            return output

    elif tool_name == "get_character_relationship":
        name = _safe_str(arguments.get("name"))
        limit = _safe_int(arguments.get("limit"), default=10, max_val=30)

        co = P.get_character_co_occurrences(missions, name, top_n=limit)
        if not co:
            return f"未找到角色：{name} 或无共现数据"

        output = f"# {name} 的角色关系网络\n\n"
        output += f"## 共现角色 Top {len(co)}\n\n"
        for i, c in enumerate(co, 1):
            output += f"{i}. **{c['name']}** - {c['count']} 次共现\n"
            # 找共同任务
            common_missions = []
            for m in missions:
                if name in m.speakers and c["name"] in m.speakers:
                    common_missions.append(m.title)
                    if len(common_missions) >= 3:
                        break
            if common_missions:
                output += f"   共同任务：{', '.join(common_missions)}\n"
        return output

    elif tool_name == "get_character_story":
        name = _safe_str(arguments.get("name"))
        section = _safe_str(arguments.get("section"))
        import character_stories as CS

        char = CS.get_character_story(name)
        if not char:
            return f"未找到角色故事：{name}"

        if section:
            # 只返回指定段落
            story = char.get("故事", "")
            import re as _re
            sections = _re.split(r'(\n【[^】]+】\n?)', story)
            for i in range(0, len(sections) - 1, 2):
                title_part = sections[i+1] if i+1 < len(sections) else ""
                content_part = sections[i+2] if i+2 < len(sections) else ""
                title = title_part.replace("\n", "").strip("【】")
                if section in title:
                    return f"# {char.get('name', name)} - {title}\n\n{content_part.strip()}"
            return f"未找到段落：{section}"

        # 返回完整故事
        return CS.format_character_story(name)

    elif tool_name == "search_books":
        query = _safe_str(arguments.get("query"))
        limit = _safe_int(arguments.get("limit"), default=10, max_val=50)
        import books as BK

        results = BK.search_books(query, limit=limit)
        if not results:
            return f"未找到包含 '{query}' 的书籍"

        output = f"找到 {len(results)} 本书：\n\n"
        for i, book in enumerate(results, 1):
            output += f"{i}. **{book.title}**\n"
            if book.region:
                output += f"   所属：{book.region}\n"
            if book.version:
                output += f"   版本：v{book.version}\n"
            if book.characters:
                output += f"   相关角色：{book.characters}\n"
            if book.content:
                output += f"   内容预览：{book.content[:100]}...\n"
            output += "\n"
        return output

    elif tool_name == "get_book_info":
        title = _safe_str(arguments.get("title"))
        import books as BK

        return BK.format_book_info(title)

    elif tool_name == "search_lore":
        query = _safe_str(arguments.get("query"))
        category = _safe_str(arguments.get("category"))
        limit = _safe_int(arguments.get("limit"), default=10, max_val=30)
        import lore as LO

        results = LO.search_lore(query, limit=limit)
        if category:
            results = [r for r in results if r.category == category]

        if not results:
            return f"未找到包含 '{query}' 的设定资料"

        output = f"找到 {len(results)} 条设定资料：\n\n"
        for i, entry in enumerate(results, 1):
            output += f"{i}. **{entry.title}**（{entry.category}）\n"
            output += f"   {entry.content[:100]}...\n\n"
        return output

    elif tool_name == "get_lore_info":
        title = _safe_str(arguments.get("title"))
        category = _safe_str(arguments.get("category"))
        import lore as LO

        return LO.format_lore_info(title, category)

    return f"未知工具：{tool_name}"


def call_llm_with_tools(config: AIConfig, messages: list[dict], missions, max_rounds: int = 5) -> tuple[str, list[dict], Optional[str]]:
    """带工具调用的 LLM 调用（非流式版本，保留兼容）

    支持多轮工具调用，直到 AI 不再请求工具或达到最大轮数。
    """
    if not config.api_key:
        return "", [], "未配置 API Key"

    final_answer, tool_log, error, _ = call_llm_with_tools_stream(config, messages, missions, max_rounds, stream_final=True)
    return final_answer, tool_log, error


def call_llm_with_tools_stream(
    config: AIConfig,
    messages: list[dict],
    missions,
    max_rounds: int = 5,
    stream_final: bool = True,
) -> Iterator[tuple[str, any]]:
    """带工具调用的流式 LLM 调用

    多轮思考 + 工具调用 + 实时输出：
    1. AI 决定是否调用工具
    2. 如果调用工具，yield ("tool_call", {name, arguments})
    3. 执行工具，yield ("tool_result", {name, result})
    4. 继续下一轮，让 AI 处理工具结果
    5. 如果不调用工具，流式输出最终回答
       - yield ("delta", text_chunk)
       - yield ("done", full_text)

    Yields:
        ("thinking", round_idx) - 开始第 N 轮思考
        ("tool_call", {name, arguments}) - 工具调用请求
        ("tool_result", {name, arguments, result}) - 工具执行结果
        ("delta", text_chunk) - 流式回答增量
        ("done", full_text) - 完成
        ("error", error_msg) - 错误
        ("fallback", None) - 回退到无工具模式
    """
    if not config.api_key:
        yield ("error", "未配置 API Key")
        return "", [], "未配置 API Key", 0

    base_url = get_effective_base_url(config)
    if not base_url:
        yield ("error", "未配置 API 端点")
        return "", [], "未配置 API 端点", 0

    headers = _get_headers(config)
    proxies = _get_proxies(config)
    url = f"{base_url.rstrip('/')}/chat/completions"
    tool_calls_log = []
    current_messages = messages.copy()

    try:
        import requests
    except ImportError:
        requests = None

    for round_idx in range(max_rounds):
        yield ("thinking", round_idx + 1)

        # 检测重复调用：如果同一工具+相同参数已调用过 2 次，强制终止
        current_call_signature = None

        # 第一轮或工具调用后，用非流式获取是否需要工具
        # 最后一轮（无工具调用）用流式输出
        payload = {
            "model": config.model,
            "messages": current_messages,
            "temperature": config.temperature,
            "max_tokens": config.max_tokens,
            "stream": False,  # 先非流式判断是否调用工具
            "tools": TOOLS,
            "tool_choice": "auto",
        }

        try:
            if requests:
                response = requests.post(url, json=payload, headers=headers, timeout=60, proxies=proxies)
                response.raise_for_status()
                result = response.json()
            else:
                req_data = json.dumps(payload).encode("utf-8")
                req = urllib.request.Request(url, data=req_data, headers=headers, method="POST")
                with urllib.request.urlopen(req, timeout=60) as resp:
                    result = json.loads(resp.read().decode("utf-8"))

            choice = result.get("choices", [{}])[0]
            message = choice.get("message", {})

            # 检查是否有工具调用
            if message.get("tool_calls"):
                # 添加 assistant 消息（含 tool_calls）
                current_messages.append({
                    "role": "assistant",
                    "content": message.get("content", ""),
                    "tool_calls": message["tool_calls"],
                })

                # 执行每个工具调用
                for tc in message["tool_calls"]:
                    tool_name = tc.get("function", {}).get("name", "")
                    try:
                        arguments = json.loads(tc.get("function", {}).get("arguments", "{}"))
                    except json.JSONDecodeError:
                        arguments = {}

                    # 检测完全相同的重复调用（同名+同参数），允许 3 次
                    call_sig = (tool_name, json.dumps(arguments, sort_keys=True))
                    repeat_count = sum(1 for log in tool_calls_log
                                      if log["name"] == tool_name
                                      and json.dumps(log["arguments"], sort_keys=True) == json.dumps(arguments, sort_keys=True))
                    if repeat_count >= 3:
                        # 完全相同的调用超过 3 次，跳过
                        current_messages.append({
                            "role": "tool",
                            "tool_call_id": tc.get("id", ""),
                            "content": f"此工具已用相同参数调用过 {repeat_count} 次。如果你需要不同信息，请调整参数；如果已有足够信息，请直接回答。",
                        })
                        continue

                    # 通知 UI 工具调用开始
                    yield ("tool_call", {"name": tool_name, "arguments": arguments})

                    # 执行工具
                    tool_result = execute_tool(tool_name, arguments, missions)

                    # 记录日志
                    tool_calls_log.append({
                        "name": tool_name,
                        "arguments": arguments,
                        "result": tool_result[:500],
                    })

                    # 通知 UI 工具执行结果
                    yield ("tool_result", {
                        "name": tool_name,
                        "arguments": arguments,
                        "result": tool_result,
                    })

                    # 添加工具结果消息
                    current_messages.append({
                        "role": "tool",
                        "tool_call_id": tc.get("id", ""),
                        "content": tool_result,
                    })
                # 继续下一轮
                continue
            else:
                # 没有工具调用，流式输出最终回答
                # 重新发起流式请求
                if stream_final:
                    yield ("delta_start", None)
                    # 用流式重新请求
                    stream_payload = {
                        "model": config.model,
                        "messages": current_messages,
                        "temperature": config.temperature,
                        "max_tokens": config.max_tokens,
                        "stream": True,
                    }
                    full_text = ""
                    try:
                        if requests:
                            with requests.post(url, json=stream_payload, headers=headers, timeout=60, stream=True, proxies=proxies) as stream_resp:
                                stream_resp.raise_for_status()
                                for line in stream_resp.iter_lines(decode_unicode=True):
                                    if not line:
                                        continue
                                    if line.startswith("data: "):
                                        data = line[6:]
                                        if data == "[DONE]":
                                            break
                                        try:
                                            chunk = json.loads(data)
                                            delta = chunk.get("choices", [{}])[0].get("delta", {})
                                            content = delta.get("content", "")
                                            if content:
                                                full_text += content
                                                yield ("delta", content)
                                        except json.JSONDecodeError:
                                            continue
                        else:
                            # urllib 流式
                            req_data = json.dumps(stream_payload).encode("utf-8")
                            req = urllib.request.Request(url, data=req_data, headers=headers, method="POST")
                            with urllib.request.urlopen(req, timeout=60) as resp:
                                for line in resp:
                                    line = line.decode("utf-8", errors="replace").strip()
                                    if not line or not line.startswith("data: "):
                                        continue
                                    data = line[6:]
                                    if data == "[DONE]":
                                        break
                                    try:
                                        chunk = json.loads(data)
                                        delta = chunk.get("choices", [{}])[0].get("delta", {})
                                        content = delta.get("content", "")
                                        if content:
                                            full_text += content
                                            yield ("delta", content)
                                    except json.JSONDecodeError:
                                        continue
                    except Exception as stream_err:
                        # 流式失败：尝试非流式重试（分块输出，避免一次性大段）
                        nonstream_retry_payload = {
                            "model": config.model,
                            "messages": current_messages,
                            "temperature": config.temperature,
                            "max_tokens": config.max_tokens,
                            "stream": False,
                        }
                        retry_ok = False
                        try:
                            if requests:
                                resp_r = requests.post(url, json=nonstream_retry_payload, headers=headers, timeout=60, proxies=proxies)
                                resp_r.raise_for_status()
                                result_r = resp_r.json()
                            else:
                                req_data_r = json.dumps(nonstream_retry_payload).encode("utf-8")
                                req_r = urllib.request.Request(url, data=req_data_r, headers=headers, method="POST")
                                with urllib.request.urlopen(req_r, timeout=60) as r_r:
                                    result_r = json.loads(r_r.read().decode("utf-8"))
                            content_r = result_r.get("choices", [{}])[0].get("message", {}).get("content", "")
                            if content_r and content_r.strip():
                                # 分块输出模拟流式效果
                                chunk_size = 8
                                for i in range(0, len(content_r), chunk_size):
                                    yield ("delta", content_r[i:i+chunk_size])
                                full_text = content_r
                                retry_ok = True
                        except Exception as retry_err:
                            pass
                        # 如果重试也失败，用最初非流式响应中的 content
                        if not retry_ok and not full_text.strip():
                            fallback_content = message.get("content", "")
                            if fallback_content and fallback_content.strip():
                                # 分块输出
                                chunk_size = 8
                                for i in range(0, len(fallback_content), chunk_size):
                                    yield ("delta", fallback_content[i:i+chunk_size])
                                full_text = fallback_content
                            else:
                                # 真的没内容了，给友好提示
                                friendly = "抱歉，AI 服务在生成回答时遇到问题。请稍后重试，或检查 API 配置。"
                                yield ("delta", friendly)
                                full_text = friendly

                    yield ("done", full_text)
                    return full_text, tool_calls_log, None, round_idx + 1
                else:
                    content = message.get("content", "")
                    yield ("done", content)
                    return content, tool_calls_log, None, round_idx + 1

        except Exception as e:
            error_msg = _format_http_error(e)
            # 检查是否是不支持 tools
            if "tool" in error_msg.lower() and ("not support" in error_msg.lower() or "unknown" in error_msg.lower() or "unrecognized" in error_msg.lower()):
                yield ("fallback", None)
                # 回退到流式无工具
                if stream_final:
                    simple_messages = [m for m in messages if m.get("role") != "system" or "tool" not in str(m)]
                    full_text = ""
                    for event_type, content in call_llm_stream(config, simple_messages):
                        if event_type == "delta":
                            full_text += content
                            yield ("delta", content)
                        elif event_type == "error":
                            yield ("error", content)
                            return "", tool_calls_log, content, round_idx
                    yield ("done", full_text)
                    return full_text, tool_calls_log, None, round_idx
                else:
                    answer, fallback_error = call_llm(config, messages)
                    return answer, [], fallback_error, round_idx
            yield ("error", error_msg)
            return "", tool_calls_log, error_msg, round_idx

    # 达到最大轮数，强制生成回答（不再调用工具）
    yield ("delta_start", None)
    # 构建强制回答的消息
    force_messages = current_messages.copy()
    # 添加一条系统消息要求 AI 基于已有信息回答
    force_messages.append({
        "role": "user",
        "content": "请基于已获取的信息直接回答我的问题，不要再调用工具。",
    })
    # 用不带 tools 的流式请求
    stream_payload = {
        "model": config.model,
        "messages": force_messages,
        "temperature": config.temperature,
        "max_tokens": config.max_tokens,
        "stream": True,
    }
    full_text = ""
    stream_ok = False
    try:
        if requests:
            with requests.post(url, json=stream_payload, headers=headers, timeout=60, stream=True, proxies=proxies) as stream_resp:
                stream_resp.raise_for_status()
                stream_ok = True
                for line in stream_resp.iter_lines(decode_unicode=True):
                    if not line:
                        continue
                    if line.startswith("data: "):
                        data = line[6:]
                        if data == "[DONE]":
                            break
                        try:
                            chunk = json.loads(data)
                            delta = chunk.get("choices", [{}])[0].get("delta", {})
                            content = delta.get("content", "")
                            if content:
                                full_text += content
                                yield ("delta", content)
                        except json.JSONDecodeError:
                            continue
        else:
            req_data = json.dumps(stream_payload).encode("utf-8")
            req = urllib.request.Request(url, data=req_data, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=60) as resp:
                stream_ok = True
                for line in resp:
                    line = line.decode("utf-8", errors="replace").strip()
                    if not line or not line.startswith("data: "):
                        continue
                    data = line[6:]
                    if data == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data)
                        delta = chunk.get("choices", [{}])[0].get("delta", {})
                        content = delta.get("content", "")
                        if content:
                            full_text += content
                            yield ("delta", content)
                    except json.JSONDecodeError:
                        continue
    except Exception as stream_err:
        # 流式失败，回退到非流式请求获取综合回答（不是吐出原始 tool_log）
        stream_ok = False

    # 如果流式成功且有内容，直接结束
    if stream_ok and full_text.strip():
        yield ("done", full_text)
        return full_text, tool_calls_log, None, max_rounds

    # 流式失败或为空：用非流式请求重试一次（不带 tools，避免再触发工具调用）
    if not stream_ok or not full_text.strip():
        nonstream_payload = {
            "model": config.model,
            "messages": force_messages,
            "temperature": config.temperature,
            "max_tokens": config.max_tokens,
            "stream": False,
        }
        try:
            if requests:
                resp2 = requests.post(url, json=nonstream_payload, headers=headers, timeout=60, proxies=proxies)
                resp2.raise_for_status()
                result2 = resp2.json()
            else:
                req_data2 = json.dumps(nonstream_payload).encode("utf-8")
                req2 = urllib.request.Request(url, data=req_data2, headers=headers, method="POST")
                with urllib.request.urlopen(req2, timeout=60) as r2:
                    result2 = json.loads(r2.read().decode("utf-8"))
            content2 = result2.get("choices", [{}])[0].get("message", {}).get("content", "")
            if content2 and content2.strip():
                # 模拟流式输出（分块 yield，让前端有渐进显示效果）
                chunk_size = 8  # 每次输出 8 个字符，模拟流式
                for i in range(0, len(content2), chunk_size):
                    yield ("delta", content2[i:i+chunk_size])
                full_text = content2
                yield ("done", full_text)
                return full_text, tool_calls_log, None, max_rounds
        except Exception as nonstream_err:
            pass  # 继续到下面的最终 fallback

    # 最终 fallback：友好的用户提示（不是原始 tool_log）
    if not full_text.strip():
        # 收集工具结果中的有效信息片段，组织成友好回答
        useful_results = []
        for log in tool_calls_log:
            result = log.get("result", "").strip()
            if result and "未找到" not in result and "未找到包含" not in result:
                # 截取前 200 字
                snippet = result[:200].replace("\n", " ").strip()
                if snippet:
                    useful_results.append(snippet)
        if useful_results:
            full_text = (
                "抱歉，AI 服务在生成最终回答时遇到问题。根据已检索到的信息：\n\n"
                + "\n\n".join("- " + r for r in useful_results[:3])
                + "\n\n---\n*提示：可以稍后重试，或调整问题表述。*"
            )
        else:
            full_text = (
                "抱歉，AI 服务在生成回答时遇到问题，且未检索到相关信息。\n\n"
                "*提示：请检查 API Key 配置 / 网络连接，或稍后重试。*"
            )
        # 分块输出，避免一次性大段
        chunk_size = 12
        for i in range(0, len(full_text), chunk_size):
            yield ("delta", full_text[i:i+chunk_size])

    yield ("done", full_text)
    return full_text, tool_calls_log, None, max_rounds


# ---------------------------------------------------------------------------
# 自测
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    # 测试配置加载
    config = load_config()
    print(f"当前配置: provider={config.provider}, model={config.model}")
    print(f"API Key: {'已设置' if config.api_key else '未设置'}")
    print(f"配置文件: {CONFIG_FILE}")
    print()
    print("可用预设:")
    for key, val in PRESET_PROVIDERS.items():
        print(f"  {key}: {val['name']} - {val['base_url']}")
