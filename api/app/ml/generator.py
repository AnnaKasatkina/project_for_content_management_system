import logging
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from dataclasses import dataclass
from typing import Iterable

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, pipeline

from app.core.config import Settings

logger = logging.getLogger(__name__)


class ModelUnavailableError(RuntimeError):
    pass


class InferenceTimeoutError(RuntimeError):
    pass


@dataclass(frozen=True)
class GenerationParams:
    prompt: str
    creativity: float
    max_tokens: int


class TextGenerator:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._pipeline = None
        self._executor = ThreadPoolExecutor(max_workers=settings.model_batch_size)
        self._ready = False

    @property
    def ready(self) -> bool:
        return self._ready

    def load(self) -> None:
        started = time.perf_counter()
        logger.info("model_load_started model=%s", self._settings.model_name)
        try:
            tokenizer = AutoTokenizer.from_pretrained(
                self._settings.model_name,
                cache_dir=self._settings.model_cache_dir,
            )
            model = AutoModelForCausalLM.from_pretrained(
                self._settings.model_name,
                cache_dir=self._settings.model_cache_dir,
            )
            if tokenizer.pad_token is None:
                tokenizer.pad_token = tokenizer.eos_token

            # Оптимизация инференса
            if self._settings.model_use_quantization:
                model = torch.quantization.quantize_dynamic(
                    model,
                    {torch.nn.Linear},
                    dtype=torch.qint8,
                )

            self._pipeline = pipeline(
                "text-generation",
                model=model,
                tokenizer=tokenizer,
                device=-1,
            )
            self._ready = True
            logger.info("model_load_finished duration_seconds=%.3f", time.perf_counter() - started)
        except Exception as exc:
            logger.exception("model_load_failed")
            raise ModelUnavailableError("ML-модель не загрузилась") from exc

    def close(self) -> None:
        self._executor.shutdown(wait=True, cancel_futures=False)
        self._ready = False

    def generate(self, params: GenerationParams) -> tuple[str, float]:
        # Изоляция ML-логики
        if not self._ready or self._pipeline is None:
            raise ModelUnavailableError("ML-модель не готова к инференсу")

        max_new_tokens = min(params.max_tokens, self._settings.model_max_new_tokens)
        started = time.perf_counter()
        logger.info("inference_started prompt_chars=%s max_tokens=%s", len(params.prompt), max_new_tokens)

        future = self._executor.submit(self._generate_sync, params, max_new_tokens)
        try:
            # Управление ресурсами
            text = future.result(timeout=self._settings.model_inference_timeout_seconds)
        except FuturesTimeoutError as exc:
            future.cancel()
            logger.exception("inference_timeout")
            raise InferenceTimeoutError("Инференс превысил лимит времени") from exc
        except Exception as exc:
            logger.exception("inference_failed")
            raise ModelUnavailableError("Ошибка инференса ML-модели") from exc

        duration = time.perf_counter() - started
        logger.info("inference_finished duration_seconds=%.3f", duration)
        return text, duration

    def generate_batch(self, batch: Iterable[GenerationParams]) -> list[tuple[str, float]]:
        # Управление ресурсами
        return [self.generate(params) for params in list(batch)[: self._settings.model_batch_size]]

    def _generate_sync(self, params: GenerationParams, max_new_tokens: int) -> str:
        assert self._pipeline is not None
        result = self._pipeline(
            params.prompt,
            do_sample=params.creativity > 0,
            temperature=max(params.creativity, 0.01),
            max_new_tokens=max_new_tokens,
            pad_token_id=self._pipeline.tokenizer.eos_token_id,
            num_return_sequences=1,
        )
        generated = result[0]["generated_text"]
        return generated.strip()
