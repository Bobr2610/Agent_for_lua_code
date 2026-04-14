import streamlit as st
import requests
import os

API_URL = os.environ.get("API_URL", "http://127.0.0.1:8080")

st.set_page_config(page_title="LocalScript Demo", layout="wide")

st.title("LocalScript: Lua Assistant")
st.markdown(f"UI-клиент для генерации Lua-кода через API: {API_URL}")

if "messages" not in st.session_state:
    st.session_state.messages = []
if "session_id" not in st.session_state:
    st.session_state.session_id = None
if "pending_clarification" not in st.session_state:
    st.session_state.pending_clarification = []
if "clarification_answers" not in st.session_state:
    st.session_state.clarification_answers = {}
if "pending_permissions" not in st.session_state:
    st.session_state.pending_permissions = []
if "permission_replies" not in st.session_state:
    st.session_state.permission_replies = {}

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if "code" in msg and msg["code"]:
            st.code(msg["code"], language="lua")
        if "metrics" in msg and msg["metrics"]:
            caption_parts = []
            if "latency" in msg["metrics"]:
                caption_parts.append(f"Latency: {msg['metrics']['latency']:.2f} ms")
            if "vram" in msg["metrics"]:
                caption_parts.append(f"Peak VRAM: {msg['metrics']['vram']:.2f} MB")
            if caption_parts:
                st.caption(" | ".join(caption_parts))

prompt = st.chat_input("Опиши задачу (например, 'Напиши функцию факториала')...")

if prompt:
    prompt_to_send = prompt
    if st.session_state.pending_permissions:
        st.session_state.messages.append({"role": "user", "content": prompt})
        action = st.session_state.pending_permissions.pop(0)
        answer = prompt.strip().lower()
        st.session_state.permission_replies[action] = "allow" if answer in {"allow", "yes", "y", "да"} else "deny"
        prompt_to_send = st.session_state.last_prompt
        if st.session_state.pending_permissions:
            next_action = st.session_state.pending_permissions[0]
            with st.chat_message("assistant"):
                st.markdown(f"Требуется разрешение для `{next_action}`. Ответь `allow` или `deny`.")
            st.session_state.messages.append(
                {"role": "assistant", "content": f"Требуется разрешение для `{next_action}`. Ответь `allow` или `deny`."}
            )
            st.stop()
    elif st.session_state.pending_clarification:
        # Treat as an answer to clarification instead
        st.session_state.messages.append({"role": "user", "content": prompt})
        
        # We just grab the first question to answer for simplicity
        q = st.session_state.pending_clarification.pop(0)
        st.session_state.clarification_answers[q] = prompt
        
        if not st.session_state.pending_clarification:
            prompt_to_send = st.session_state.last_prompt # use original prompt
        else:
            with st.chat_message("user"):
                st.markdown(prompt)
            with st.chat_message("assistant"):
                next_q = st.session_state.pending_clarification[0]
                st.markdown(f"**Уточнение:** {next_q}")
                st.session_state.messages.append({"role": "assistant", "content": f"**Уточнение:** {next_q}"})
            st.stop()
    else:
        st.session_state.messages.append({"role": "user", "content": prompt})
        st.session_state.clarification_answers = {}
        st.session_state.last_prompt = prompt
        prompt_to_send = prompt

    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Обработка запроса..."):
            try:
                payload = {
                    "prompt": prompt_to_send,
                    "session_id": st.session_state.session_id,
                    "clarification_answers": st.session_state.clarification_answers,
                    "permission_replies": st.session_state.permission_replies,
                }
                
                resp = requests.post(f"{API_URL}/generate", json=payload, timeout=120)
                if resp.status_code == 200:
                    data = resp.json()
                    st.session_state.session_id = data.get("session_id")
                    
                    if data.get("status") == "need_clarification":
                        st.session_state.pending_clarification = data.get("questions", [])
                        if st.session_state.pending_clarification:
                            q = st.session_state.pending_clarification[0]
                            st.markdown(f"Требуется уточнение: {q}")
                            st.session_state.messages.append({"role": "assistant", "content": f"Требуется уточнение: {q}"})
                    elif data.get("status") == "need_permission":
                        st.session_state.pending_permissions = data.get("permission_requests", [])
                        st.session_state.permission_replies = {}
                        if st.session_state.pending_permissions:
                            action = st.session_state.pending_permissions[0]
                            ask_text = f"Требуется разрешение для `{action}`. Ответь `allow` или `deny`."
                            st.markdown(ask_text)
                            st.session_state.messages.append({"role": "assistant", "content": ask_text})
                    else:
                        code = data.get("code")
                        iterations = data.get("iterations", 0)
                        
                        msg_str = f"Статус генерации: {data.get('status')} (Итераций исправления: {iterations})"
                        st.markdown(msg_str)
                        if code:
                            st.code(code, language="lua")
                        
                        # Metrics Extraction
                        metrics = data.get("metrics", {})
                        runtime = data.get("runtime", {})
                        latency = metrics.get("p95_latency_ms", runtime.get("latency_ms"))
                        vram = metrics.get("peak_vram_mb")
                        
                        caption_parts = []
                        if latency is not None:
                            caption_parts.append(f"Latency: {latency:.2f} ms")
                        if vram is not None:
                            caption_parts.append(f"Peak VRAM: {vram:.2f} MB")
                        if caption_parts:
                            st.caption(" | ".join(caption_parts))
                        
                        if data.get("errors"):
                            st.error("\n".join(data["errors"]))
                            
                        stored_metrics = {}
                        if latency is not None:
                            stored_metrics["latency"] = latency
                        if vram is not None:
                            stored_metrics["vram"] = vram

                        st.session_state.messages.append({
                            "role": "assistant", 
                            "content": msg_str, 
                            "code": code,
                            "metrics": stored_metrics
                        })
                else:
                    st.error(f"Failed to call API: {resp.text}")
            except Exception as e:
                st.error(f"Error connecting to API: {e}")

