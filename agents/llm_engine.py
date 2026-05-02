"""
HomeschoolAI — agents/llm_engine.py
Local LLM wrapper using llama-cpp-python.

• Model  : Microsoft Phi-3 Mini 4K Instruct (Q4 quantised, ~2.2 GB)
• Source : microsoft/Phi-3-mini-4k-instruct-gguf  (HuggingFace)
• Format : phi3  (llama-cpp-python chat format)
• GPU    : Metal acceleration via n_gpu_layers=1  (Apple Silicon)
• Singleton — model loaded once, reused across all agent calls.
"""

import os
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import (
    CHAT_MODEL_PATH, HF_REPO_ID, HF_FILENAME,
    N_CTX, N_THREADS, N_GPU_LAYERS, MAX_TOKENS, TEMPERATURE, MODELS_DIR,
)

_llm          = None
_lock         = threading.Lock()
_loading      = False
_load_error: str | None = None

# Phi-3 Mini embeds its jinja2 chat template in the GGUF metadata.
# Passing chat_format=None tells llama-cpp-python to use that embedded template
# automatically — no hard-coded format name needed (avoids "Invalid chat handler").
_CHAT_FORMAT  = None
_MODEL_LABEL  = "Phi-3 Mini 4K"


# ─────────────────────────────────────────────────────────────────────────────
def _load_llm():
    """Load Phi-3 Mini — local GGUF or HuggingFace download (first run only)."""
    global _llm, _loading, _load_error

    with _lock:
        if _llm is not None:
            return _llm

        _loading = True
        try:
            from llama_cpp import Llama

            model_path = CHAT_MODEL_PATH

            if model_path and os.path.isfile(model_path):
                # ── Local model found ─────────────────────────────────────
                print(f"[LLM] Loading {_MODEL_LABEL} from:\n  {model_path}")
                _llm = Llama(
                    model_path=model_path,
                    n_ctx=N_CTX,
                    n_threads=N_THREADS,
                    n_gpu_layers=N_GPU_LAYERS,   # Metal on Apple Silicon
                    chat_format=_CHAT_FORMAT,
                    verbose=False,
                )
            else:
                # ── Download via huggingface_hub then load ────────────────
                print(
                    f"[LLM] Local GGUF not found.\n"
                    f"      Downloading {HF_REPO_ID} / {HF_FILENAME}\n"
                    f"      (~2.2 GB — one-time download, cached afterwards)"
                )
                from huggingface_hub import hf_hub_download
                downloaded_path = hf_hub_download(
                    repo_id=HF_REPO_ID,
                    filename=HF_FILENAME,
                    local_dir=MODELS_DIR,
                )
                print(f"[LLM] Downloaded to: {downloaded_path}")
                _llm = Llama(
                    model_path=downloaded_path,
                    n_ctx=N_CTX,
                    n_threads=N_THREADS,
                    n_gpu_layers=N_GPU_LAYERS,
                    chat_format=_CHAT_FORMAT,
                    verbose=False,
                )

            print(f"[LLM] {_MODEL_LABEL} ready ✓")

        except Exception as e:
            _load_error = str(e)
            print(f"[LLM] ERROR loading model: {e}")
            _llm = None
        finally:
            _loading = False

    return _llm


# ─────────────────────────────────────────────────────────────────────────────
def chat(
    system_prompt: str,
    user_message: str,
    history: list | None = None,
    max_tokens: int = MAX_TOKENS,
    temperature: float = TEMPERATURE,
    stream: bool = False,
) -> str:
    """
    Send a chat message to Phi-3 Mini.

    Args:
        system_prompt : Agent's role / instructions.
        user_message  : The user's (or orchestrator's) message.
        history       : Optional list of previous {role, content} dicts.
        max_tokens    : Max tokens to generate.
        temperature   : Sampling temperature.
        stream        : Ignored here — use stream_chat() for streaming.

    Returns:
        Generated text as a string.
    """
    llm = _load_llm()
    if llm is None:
        return f"[Error] Model not available: {_load_error}"

    messages = [{"role": "system", "content": system_prompt}]
    if history:
        messages.extend(history)
    messages.append({"role": "user", "content": user_message})

    try:
        response = llm.create_chat_completion(
            messages=messages,
            max_tokens=max_tokens,
            temperature=temperature,
            stream=False,
            repeat_penalty=1.1,
            top_k=40,
            top_p=0.95,
        )
        return response["choices"][0]["message"]["content"].strip()
    except Exception as e:
        return f"[LLM Error] {e}"


def stream_chat(
    system_prompt: str,
    user_message: str,
    history: list | None = None,
    max_tokens: int = MAX_TOKENS,
    temperature: float = TEMPERATURE,
):
    """
    Streaming version — yields text chunks as they are generated.
    Use this for the chat UI to show real-time output.
    """
    llm = _load_llm()
    if llm is None:
        yield f"[Error] Model not available: {_load_error}"
        return

    messages = [{"role": "system", "content": system_prompt}]
    if history:
        messages.extend(history)
    messages.append({"role": "user", "content": user_message})

    try:
        for chunk in llm.create_chat_completion(
            messages=messages,
            max_tokens=max_tokens,
            temperature=temperature,
            stream=True,
            repeat_penalty=1.1,
        ):
            delta = chunk["choices"][0].get("delta", {})
            text  = delta.get("content", "")
            if text:
                yield text
    except Exception as e:
        yield f"[LLM Error] {e}"


def is_model_ready() -> bool:
    """Non-blocking check — returns True if model is loaded."""
    return _llm is not None


def get_model_status() -> str:
    if _llm is not None:
        return "ready"
    if _loading:
        return "loading"
    if _load_error:
        return f"error: {_load_error}"
    return "not_loaded"


def preload():
    """Call this at startup to begin model loading in the background."""
    t = threading.Thread(target=_load_llm, daemon=True, name="LLMLoader")
    t.start()
    return t
