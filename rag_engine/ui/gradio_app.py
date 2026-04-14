import gradio as gr
import json
import logging
import asyncio

from rag_engine.api.stream_helpers import generate_chat_response
from rag_engine.config.settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


async def chat_fn(message: str, history: list[list[str]]) -> tuple[str, list[list[str]]]:
    """Chat function for Gradio interface."""
    
    history_formatted = []
    for user_msg, bot_msg in history:
        history_formatted.append({"user": user_msg, "assistant": bot_msg})
    
    full_response = ""
    
    async for event in generate_chat_response(message, history_formatted):
        try:
            data = json.loads(event.replace("data: ", ""))
            if "text" in data:
                full_response += data["text"]
            elif "error" in data:
                full_response += f"\n[Error: {data['error']}]"
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse SSE event: {e}")
        except Exception as e:
            logger.error(f"Error processing SSE event: {e}")
    
    history.append([message, full_response])
    return "", history


def create_gradio_app():
    """Create Gradio chat interface."""
    
    with gr.Blocks(title="LocalScript RAG Engine") as demo:
        gr.Markdown("# 🤖 LocalScript RAG Engine")
        gr.Markdown("AI-агент для генерации Lua-скриптов в LowCode среде")
        
        chatbot = gr.Chatbot(
            height=500,
            show_copy_button=True,
        )
        
        with gr.Row():
            msg = gr.Textbox(
                label="Запрос",
                placeholder="Опишите задачу на естественном языке...",
                scale=4,
            )
            submit_btn = gr.Button("Отправить", variant="primary", scale=1)
        
        gr.Examples(
            examples=[
                ["Из полученного списка email получи последний"],
                ["Увеличь значение try_count_n на каждой итерации"],
                ["Конвертируй время в unix-формат"],
                ["Отфильтруй элементы где есть Discount или Markdown"],
            ],
            inputs=msg,
        )
        
        msg.submit(chat_fn, inputs=[msg, chatbot], outputs=[msg, chatbot])
        submit_btn.click(chat_fn, inputs=[msg, chatbot], outputs=[msg, chatbot])
        
        gr.Markdown("""
### Как использовать
1. Опишите задачу на русском или английском языке
2. Агент проанализирует запрос и найдет релевантные примеры
3. Сгенерирует Lua код и проверит его валидность
4. Вернет результат в формате JSON

### Ограничения
- Используется Lua 5.5
- Нельзя использовать JsonPath
- Доступ к переменным через wf.vars или wf.initVariables
        """)
    
    return demo


def launch_gradio(
    server_name: str | None = None,
    server_port: int | None = None,
    share: bool = False,
) -> None:
    """Launch Gradio interface."""
    demo = create_gradio_app()
    
    server = server_name or settings.HOST
    port = server_port or settings.PORT + 1
    
    demo.launch(
        server_name=server,
        server_port=port,
        share=share,
    )


if __name__ == "__main__":
    launch_gradio()