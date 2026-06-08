import os
import time
from typing import Any

import pandas as pd
import requests
import streamlit as st

API_BASE_URL = os.getenv("API_BASE_URL", "http://api:8000").rstrip("/")

st.set_page_config(page_title="GENERATOR_3000", page_icon="T", layout="wide")


def api_request(method: str, path: str, **kwargs: Any) -> requests.Response:
    # Слабая связность
    # Изоляция в сети
    return requests.request(method, f"{API_BASE_URL}{path}", timeout=10, **kwargs)


def show_backend_error(response: requests.Response | None = None) -> None:
    # Обработка сбоев
    if response is not None and response.status_code == 503:
        st.error("Сервис временно недоступен. Попробуйте позже.")
    else:
        st.error("Не удалось получить ответ от сервиса. Проверьте состояние backend.")


st.title("GENERATOR_3000")

with st.sidebar:
    st.header("Состояние")
    try:
        # Визуальный интерфейс сервиса
        health_response = api_request("GET", "/health")
        if health_response.ok:
            health = health_response.json()
            st.json(health)
        else:
            show_backend_error(health_response)
    except requests.RequestException:
        show_backend_error()

prompt = st.text_area(
    "Промпт",
    value="Продолжи текст: учебный ML-сервис на FastAPI помогает",
    height=140,
)

col_a, col_b = st.columns(2)
with col_a:
    creativity = st.slider("Creativity", min_value=0.0, max_value=1.0, value=0.7, step=0.05)
with col_b:
    max_tokens = st.slider("Max tokens", min_value=8, max_value=256, value=96, step=8)

if st.button("Сгенерировать", type="primary"):
    try:
        # Визуальный интерфейс сервиса
        response = api_request(
            "POST",
            "/generate",
            json={"prompt": prompt, "creativity": creativity, "max_tokens": max_tokens},
        )
    except requests.RequestException:
        show_backend_error()
    else:
        if response.status_code == 202:
            task = response.json()
            task_id = task["task_id"]
            progress = st.progress(0, text="Задача поставлена в очередь")
            result_box = st.empty()

            # UX асинхронности
            for tick in range(120):
                time.sleep(1)
                try:
                    status_response = api_request("GET", f"/tasks/{task_id}")
                except requests.RequestException:
                    show_backend_error()
                    break
                if not status_response.ok:
                    show_backend_error(status_response)
                    break

                status_payload = status_response.json()
                state = status_payload["state"]
                progress.progress(min((tick + 1) / 120, 0.95), text=f"Статус: {state}")
                if state == "SUCCESS":
                    progress.progress(1.0, text="Готово")
                    result_box.success(status_payload["result"])
                    break
                if state == "FAILURE":
                    result_box.error(status_payload.get("error") or "Задача завершилась ошибкой")
                    break
            else:
                result_box.warning("Задача выполняется дольше ожидаемого. Проверьте историю позже.")
        else:
            show_backend_error(response)

st.divider()
st.subheader("История")
try:
    # Визуальный интерфейс сервиса
    history_response = api_request("GET", "/history", params={"limit": 50})
    if history_response.ok:
        history = history_response.json()
        if history:
            frame = pd.DataFrame(history)
            st.dataframe(
                frame[["created_at", "prompt", "result", "creativity", "max_tokens", "inference_time_seconds"]],
                use_container_width=True,
                hide_index=True,
            )
            chart_frame = frame[["created_at", "inference_time_seconds", "max_tokens", "creativity"]].copy()
            chart_frame["created_at"] = pd.to_datetime(chart_frame["created_at"])
            chart_frame = chart_frame.sort_values("created_at").set_index("created_at")
            # Визуальная репрезентация
            st.line_chart(chart_frame[["inference_time_seconds", "max_tokens"]])
            st.bar_chart(chart_frame[["creativity"]])
        else:
            st.info("История пока пустая.")
    else:
        show_backend_error(history_response)
except requests.RequestException:
    show_backend_error()
