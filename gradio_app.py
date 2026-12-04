# if you dont use pipenv uncomment the following:
# from dotenv import load_dotenv
# load_dotenv()

# VoiceBot UI with Gradio

import os
import threading
import time
import gradio as gr
print("1. Starting")

from dotenv import load_dotenv
print("2. dotenv loaded")

from core.conversation import clear_history
print("3. conversation loaded")

from core.consultation_manager import consultation_manager
print("4. consultation manager loaded")

from core.doctor_engine import doctor_engine
print("5. doctor engine loaded")

load_dotenv()
# Conversation Memory
conversation_history = []

system_prompt = """You have to act as a professional doctor, i know you are not but this is for learning purpose.
What's in this image?. Do you find anything wrong with it medically?
If you make a differential, suggest some remedies for them. Donot add any numbers or special characters in
your response. Your response should be in one long paragraph. Also always answer as if you are answering to a real person.
Donot say 'In the image I see' but say 'With what I see, I think you have ....'
Dont respond as an AI model in markdown, your answer should mimic that of an actual doctor not an AI bot,
Keep your answer concise (max 2 sentences). No preamble, start your answer right away please. make the interface like gpt"""


def _is_final_report_stage(history, image_filepath):
    """
    Detects whether this turn will trigger the final assessment & PDF report
    (so live % progress is shown ONLY on the final stage, while normal turns
    keep Gradio's standard processing indicator).
    """
    if image_filepath is not None:
        return True

    try:
        for attr in ("is_complete", "completed", "ready_for_report", "final_stage"):
            if hasattr(consultation_manager, attr) and getattr(consultation_manager, attr):
                return True

        q_count = getattr(consultation_manager, "question_count", None)
        max_q = getattr(consultation_manager, "max_questions", 5)
        if isinstance(q_count, int) and q_count >= (max_q - 1):
            return True
    except Exception:
        pass

    user_turns = sum(1 for msg in history if msg.get("role") == "user")
    return user_turns >= 4


def _progress_stage_label(pct: int) -> str:
    if pct < 25:
        return "Analyzing patient symptoms..."
    if pct < 50:
        return "Retrieving clinical knowledge..."
    if pct < 75:
        return "Generating doctor assessment..."
    if pct < 90:
        return "Synthesizing doctor's voice..."
    return "Formatting & compiling PDF report..."


def _build_progress_html(pct: int, label: str) -> str:
    return (
        f"<div class='report-status-wait'>"
        f"<div style='display:flex;justify-content:space-between;margin-bottom:4px;'>"
        f"<span>⏳ {label}</span><span><b>{pct}%</b></span>"
        f"</div>"
        f"<div style='width:100%;height:6px;background:#1f2937;border-radius:999px;overflow:hidden;'>"
        f"<div style='width:{pct}%;height:100%;background:linear-gradient(90deg,#10b981,#34d399);transition:width 0.4s ease;'></div>"
        f"</div>"
        f"</div>"
    )


# ---------------- UI ---------------- #
# -----------------------------
# Chat Handler
# -----------------------------

def send_message(
    patient_text,
    audio_filepath,
    image_filepath,
    history
):
    if history is None:
        history = []

    # -----------------------------
    # Validation
    # -----------------------------
    if (
        (patient_text is None or patient_text.strip() == "")
        and
        audio_filepath is None
    ):
        yield (
            history,
            history,
            "",
            None,
            None,
            ""
        )
        return

    display_user_msg = patient_text.strip() if (patient_text and patient_text.strip()) else "🎤 Voice message"
    is_final = _is_final_report_stage(history, image_filepath)

    # -----------------------------
    # Run Doctor Engine in Background Thread so UI can stream live %
    # -----------------------------
    worker_state = {"result": None, "error": None, "done": False}

    def _run_engine():
        try:
            worker_state["result"] = doctor_engine.run(
                patient_text=patient_text,
                audio_path=audio_filepath,
                image_path=image_filepath,
                system_prompt=system_prompt
            )
        except Exception as exc:
            worker_state["error"] = exc
        finally:
            worker_state["done"] = True

    thread = threading.Thread(target=_run_engine, daemon=True)
    thread.start()

    if is_final:
        # Stream smooth dynamic percentage from 8% up to 96% until backend finishes
        start_time = time.time()
        pct = 8
        while not worker_state["done"]:
            elapsed = time.time() - start_time
            # Smooth asymptotic curve: reaches ~50% at 15s, ~80% at 35s, caps at 96%
            pct = min(96, max(8, int(96 * (1 - pow(2.71828, -elapsed / 22.0)))))
            stage_label = _progress_stage_label(pct)

            temp_history = list(history)
            temp_history.append({"role": "user", "content": display_user_msg})
            temp_history.append({
                "role": "assistant",
                "content": f"⏳ {stage_label} ({pct}%)"
            })

            yield (
                temp_history,
                history,
                "",
                None,
                None,
                _build_progress_html(pct, "Preparing report...")
            )
            time.sleep(0.8)
    else:
        # Normal turns: show user message immediately and keep Gradio's processing sign active
        temp_history = list(history)
        temp_history.append({"role": "user", "content": display_user_msg})
        yield (
            temp_history,
            history,
            "",
            None,
            None,
            ""
        )
        thread.join()

    if worker_state["error"] is not None:
        print(f"[DOCTOR ENGINE ERROR] {worker_state['error']}")
        history.append({"role": "user", "content": display_user_msg})
        history.append({
            "role": "assistant",
            "content": "Sorry, I encountered a temporary server issue while processing your request. Please try sending your message again."
        })
        yield (
            history,
            history,
            "",
            None,
            None,
            ""
        )
        return

    result = worker_state["result"]
    print("=" * 50)
    print(result)
    print(type(result))
    print("=" * 50)

    # -----------------------------
    # Patient Bubble
    # -----------------------------
    history.append(
        {
            "role": "user",
            "content": result.get("patient", display_user_msg)
        }
    )

    # -----------------------------
    # Doctor Bubble
    # -----------------------------
    doctor_reply = result.get("doctor", "")

    if isinstance(doctor_reply, dict):
        doctor_reply = doctor_reply.get("message", str(doctor_reply))

    history.append(
        {
            "role": "assistant",
            "content": doctor_reply
        }
    )

    # -----------------------------
    # Safe File Path Validation
    # -----------------------------
    audio_out = result.get("audio")
    if not audio_out or not os.path.exists(audio_out) or os.path.getsize(audio_out) == 0:
        audio_out = None

    report_out = result.get("report")
    if not report_out or not os.path.exists(report_out) or os.path.getsize(report_out) == 0:
        report_out = None

    status_html = (
        "<div class='report-status-ready'>✅ Report Ready (100%) — Download below</div>"
        if report_out else ""
    )

    # -----------------------------
    # Final Return
    # -----------------------------
    yield (
        history,
        history,
        "",
        audio_out,
        report_out,
        status_html
    )


# -----------------------------
# Clear Chat
# -----------------------------

def clear_chat():
    clear_history()
    consultation_manager.reset()

    return (
        [],
        [],
        "",
        None,
        None,
        ""
    )


# -----------------------------
# ChatGPT Style UI (80% Width Centered, Compact Bubbles + Live % Progress)
# -----------------------------

CUSTOM_CSS = """
:root {
    --bg-outer: #070a0e;
    --bg-main: #0b0f14;
    --bg-sidebar: #0b1117;
    --bg-card: #11161d;
    --border-color: #1f2937;
    --accent: #10b981;
    --accent-hover: #059669;
    --text-main: #e6edf3;
    --text-secondary: #9aa4b2;
    --bubble-doctor: #151b23;
    --bubble-user: #0f8a6f;
    --danger: #ef4444;
    --radius-btn: 10px;
    --radius-input: 12px;
    --radius-bubble: 12px;
}

* {
    font-family: 'Inter', system-ui, 'Segoe UI', Roboto, sans-serif !important;
    box-sizing: border-box !important;
}

html, body {
    background: var(--bg-outer) !important;
    color: var(--text-main) !important;
    margin: 0 !important;
    padding: 0 !important;
    min-height: 100vh !important;
}

/* Centered 80% Width & 100% Height Container */
.gradio-container {
    background: var(--bg-main) !important;
    color: var(--text-main) !important;
    width: 80% !important;
    max-width: 80% !important;
    min-height: 100vh !important;
    margin: 0 auto !important;
    padding: 8px 14px !important;
    border-left: 1px solid var(--border-color) !important;
    border-right: 1px solid var(--border-color) !important;
}

/* Header & Title */
#header-row {
    border-bottom: 1px solid var(--border-color);
    padding: 6px 12px !important;
    align-items: center;
    overflow: hidden !important;
}

#app-title,
#app-title > div,
#app-title .prose {
    overflow: hidden !important;
    height: auto !important;
    max-height: none !important;
}

#app-title h2 {
    font-size: 20px !important;
    font-weight: 700 !important;
    color: var(--text-main) !important;
    margin: 0 !important;
    line-height: 1.3 !important;
    overflow: hidden !important;
}

/* Sidebar */
#sidebar {
    background: var(--bg-sidebar) !important;
    border-right: 1px solid var(--border-color);
    padding: 10px 12px !important;
    max-height: calc(100vh - 18px) !important;
    overflow-y: auto !important;
    display: flex !important;
    flex-direction: column !important;
    justify-content: flex-start !important;
    gap: 6px !important;
}

#sidebar-logo,
#sidebar-logo > div {
    font-size: 15px !important;
    font-weight: 700;
    color: var(--text-main);
    margin-bottom: 4px !important;
    overflow: hidden !important;
}

#new-consult-btn {
    background: var(--accent) !important;
    color: white !important;
    border-radius: var(--radius-btn) !important;
    font-weight: 600 !important;
    font-size: 13px !important;
    white-space: nowrap !important;
    padding: 0 10px !important;
    border: none !important;
    box-shadow: 0 4px 20px rgba(0,0,0,0.30);
    height: 36px !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
}

#new-consult-btn:hover {
    background: var(--accent-hover) !important;
}

#settings-btn {
    background: transparent !important;
    color: var(--text-secondary) !important;
    border: 1px solid var(--border-color) !important;
    border-radius: var(--radius-btn) !important;
    font-size: 13px !important;
    white-space: nowrap !important;
    padding: 0 10px !important;
    height: 34px !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
}

/* Compact Doctor Voice Card */
#doctor-voice-card {
    margin-top: 8px !important;
}

#doctor-voice-card .waveform-container {
    height: 38px !important;
    min-height: 38px !important;
    max-height: 38px !important;
}

#doctor-voice-card .audio-controls {
    min-height: 32px !important;
    padding: 2px 4px !important;
}

/* Report Status Banner */
#report-status-box,
#report-status-box > div {
    min-height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
    overflow: hidden !important;
}

.report-status-wait {
    background: rgba(245, 158, 11, 0.14);
    border: 1px solid rgba(245, 158, 11, 0.45);
    color: #fbbf24;
    font-size: 11px;
    font-weight: 600;
    padding: 6px 8px;
    border-radius: 8px;
    margin-bottom: 4px;
    line-height: 1.3;
}

.report-status-ready {
    background: rgba(16, 185, 129, 0.14);
    border: 1px solid rgba(16, 185, 129, 0.45);
    color: #34d399;
    font-size: 11px;
    font-weight: 600;
    padding: 6px 8px;
    border-radius: 8px;
    margin-bottom: 4px;
    line-height: 1.3;
}

/* Medical Report Card with Clinical Watermark Background Graphic */
#medical-report-card {
    margin-top: 8px !important;
}

#medical-report-card .file-wrap,
#medical-report-card .file-preview,
#medical-report-card .file-upload,
#medical-report-card > div:last-child {
    min-height: 82px !important;
    height: 82px !important;
    max-height: 82px !important;
    border: 1px solid rgba(16, 185, 129, 0.35) !important;
    border-radius: 12px !important;
    background-color: #0f1720 !important;
    background-image:
        radial-gradient(circle at 85% 20%, rgba(16, 185, 129, 0.16), transparent 55%),
        linear-gradient(135deg, rgba(16, 185, 129, 0.08) 0%, rgba(15, 23, 32, 0.92) 100%),
        url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='64' height='64' viewBox='0 0 24 24' fill='none' stroke='%2310b981' stroke-opacity='0.18' stroke-width='1.5' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z'/%3E%3Cpolyline points='14 2 14 8 20 8'/%3E%3Cline x1='12' y1='11' x2='12' y2='17'/%3E%3Cline x1='9' y1='14' x2='15' y2='14'/%3E%3C/svg%3E") !important;
    background-repeat: no-repeat !important;
    background-position: right 10px center !important;
    background-size: cover, cover, 48px 48px !important;
    overflow: hidden !important;
}

/* Chat area */
#chatbot {
    background: var(--bg-main) !important;
    border: 1px solid var(--border-color) !important;
    border-radius: var(--radius-bubble) !important;
    box-shadow: 0 4px 20px rgba(0,0,0,0.30);
    height: 48vh !important;
    min-height: 300px !important;
}

#chatbot .message.user {
    background: var(--bubble-user) !important;
    color: white !important;
    border-radius: var(--radius-bubble) !important;
}

#chatbot .message.bot {
    background: var(--bubble-doctor) !important;
    color: var(--text-main) !important;
    border-radius: var(--radius-bubble) !important;
}

/* Compact Chat Bubble Height & Text Size */
#chatbot .message,
#chatbot .message-row .message {
    padding: 6px 12px !important;
    min-height: unset !important;
    height: auto !important;
    line-height: 1.35 !important;
}

#chatbot .message > div,
#chatbot .message .prose,
#chatbot .message p,
#chatbot .message span {
    font-size: 13px !important;
    line-height: 1.35 !important;
    margin: 0 !important;
    padding: 0 !important;
    min-height: unset !important;
}

#chatbot .message-wrap {
    gap: 6px !important;
    padding: 8px 10px !important;
}

/* Input Bar */
#input-bar {
    display: flex !important;
    align-items: center !important;
    gap: 10px !important;
    background: #11161d !important;
    border: 1px solid var(--border-color) !important;
    border-radius: 14px !important;
    padding: 6px 10px !important;
    height: 48px !important;
    min-height: 48px !important;
}

#patient-textbox {
    margin: 0 !important;
    padding: 0 !important;
    min-height: auto !important;
    height: auto !important;
}

#patient-textbox > div {
    height: 34px !important;
    min-height: 34px !important;
    padding: 0 !important;
    margin: 0 !important;
}

#patient-textbox textarea {
    height: 34px !important;
    min-height: 34px !important;
    max-height: 34px !important;
    padding: 6px 12px !important;
    margin: 0 !important;
    line-height: 20px !important;
    resize: none !important;
    overflow: hidden !important;
}

/* Send Button */
#send-btn {
    flex: 0 0 110px !important;
    width: 110px !important;
    min-width: 110px !important;
    max-width: 110px !important;
    height: 34px !important;
    border-radius: 10px !important;
    white-space: nowrap !important;
}

.bottom-card-title {
    font-size: 13px !important;
    font-weight: 600 !important;
    color: var(--text-main) !important;
    margin-bottom: 4px !important;
    overflow: hidden !important;
}

/* Voice + Image Row */
#voice-image-row {
    display: flex !important;
    align-items: stretch !important;
    gap: 12px !important;
}

#voice-image-row > div:first-child,
#voice-image-row > div:last-child,
#voice-image-row .gradio-audio,
#voice-image-row .gradio-image {
    height: 150px !important;
    min-height: 150px !important;
}

#voice-image-row .upload-container,
#voice-image-row .audio-container {
    height: 116px !important;
    min-height: 116px !important;
    padding: 6px !important;
    overflow: hidden !important;
}

#voice-image-row .upload-container .wrap,
#voice-image-row .upload-container div {
    font-size: 12px !important;
    line-height: 1.25 !important;
    gap: 2px !important;
}

#voice-image-row .upload-container svg {
    width: 20px !important;
    height: 20px !important;
    margin-bottom: 2px !important;
}

#voice-image-row .waveform-container {
    min-height: 50px !important;
}

#voice-image-row .audio-controls {
    min-height: 38px !important;
}

#clear-btn {
    background: transparent !important;
    color: var(--text-secondary) !important;
    border: 1px solid var(--border-color) !important;
    border-radius: var(--radius-btn) !important;
    height: 34px !important;
    padding: 4px 12px !important;
    margin-top: 2px !important;
}

#clear-btn:hover {
    color: var(--danger) !important;
    border-color: var(--danger) !important;
}

/* ===========================
   Tablet & Mobile Responsive
=========================== */
@media (max-width: 1280px) {
    .gradio-container {
        width: 85% !important;
        max-width: 85% !important;
    }
}

@media (max-width: 1024px) {
    .gradio-container {
        width: 95% !important;
        max-width: 95% !important;
    }
}

@media (max-width: 768px) {
    .gradio-container {
        width: 100% !important;
        max-width: 100% !important;
        border: none !important;
    }

    #sidebar {
        width: 100% !important;
        min-width: 100% !important;
        max-width: 100% !important;
        max-height: none !important;
        border-right: none !important;
        border-bottom: 1px solid #1f2937;
        padding: 16px !important;
    }

    #input-bar {
        flex-wrap: wrap !important;
        height: auto !important;
    }

    #patient-textbox {
        width: 100% !important;
    }

    #send-btn {
        width: 100% !important;
        margin-top: 8px;
    }

    #voice-image-row {
        flex-direction: column !important;
    }

    #voice-image-row > div {
        width: 100% !important;
    }
}
"""

with gr.Blocks(
    title="AI Doctor",
    css=CUSTOM_CSS,
    theme=gr.themes.Base()
) as demo:

    with gr.Row():

        # -----------------------------
        # LEFT SIDEBAR
        # -----------------------------
        with gr.Column(scale=1, min_width=225, elem_id="sidebar"):

            gr.Markdown(
                "🩺 **AI Doctor**  \n🟢 Online",
                elem_id="sidebar-logo"
            )

            new_consult_btn_visual = gr.Button(
                "➕ New Consultation",
                elem_id="new-consult-btn"
            )

            settings_btn_visual = gr.Button(
                "⚙️ Settings",
                elem_id="settings-btn"
            )

            # ---------------- Doctor Voice ----------------
            with gr.Column(elem_id="doctor-voice-card"):
                gr.Markdown(
                    "🔊 **Doctor's Voice**",
                    elem_classes="bottom-card-title"
                )

                doctor_voice = gr.Audio(
                    label="Doctor Voice",
                    interactive=False,
                    show_label=False
                )

            # ---------------- Medical Report ----------------
            with gr.Column(elem_id="medical-report-card"):
                gr.Markdown(
                    "📄 **Medical Report**",
                    elem_classes="bottom-card-title"
                )

                report_status = gr.HTML(
                    value="",
                    elem_id="report-status-box"
                )

                medical_report = gr.File(
                    label="Medical Report",
                    show_label=False
                )

        # -----------------------------
        # RIGHT CONTENT
        # -----------------------------
        with gr.Column(scale=4):

            # HEADER
            with gr.Row(elem_id="header-row"):
                gr.Markdown("## AI Doctor &nbsp; 🟢 Online", elem_id="app-title")

            # CHAT AREA
            chatbot = gr.Chatbot(
                label="Conversation",
                height=365,
                type="messages",
                elem_id="chatbot"
            )

            chat_state = gr.State([])

            # INPUT BAR
            with gr.Row(elem_id="input-bar"):

                patient_text = gr.Textbox(
                    placeholder="Describe your symptoms or concerns...",
                    lines=1,
                    max_lines=1,
                    show_label=False,
                    container=False,
                    elem_id="patient-textbox"
                )

                send_btn = gr.Button(
                    "➤ Send",
                    variant="primary",
                    scale=1,
                    elem_id="send-btn"
                )

            # VOICE / IMAGE INPUTS
            with gr.Row(elem_id="voice-image-row"):

                audio_input = gr.Audio(
                    sources=["microphone"],
                    type="filepath",
                    label="Voice"
                )

                image_input = gr.Image(
                    type="filepath",
                    label="Medical Image"
                )

            clear_btn = gr.Button("Clear", elem_id="clear-btn")

    # -----------------------------
    # Events (show_progress="full" keeps Gradio's processing sign visible on every turn)
    # -----------------------------

    send_btn.click(
        fn=send_message,
        inputs=[
            patient_text,
            audio_input,
            image_input,
            chat_state
        ],
        outputs=[
            chatbot,
            chat_state,
            patient_text,
            doctor_voice,
            medical_report,
            report_status
        ],
        show_progress="full"
    )

    patient_text.submit(
        fn=send_message,
        inputs=[
            patient_text,
            audio_input,
            image_input,
            chat_state
        ],
        outputs=[
            chatbot,
            chat_state,
            patient_text,
            doctor_voice,
            medical_report,
            report_status
        ],
        show_progress="full"
    )

    clear_btn.click(
        fn=clear_chat,
        outputs=[
            chatbot,
            chat_state,
            patient_text,
            doctor_voice,
            medical_report,
            report_status
        ]
    )

    new_consult_btn_visual.click(
        fn=clear_chat,
        outputs=[
            chatbot,
            chat_state,
            patient_text,
            doctor_voice,
            medical_report,
            report_status
        ]
    )


# -----------------------------
# Launch
# -----------------------------

demo.queue(default_concurrency_limit=2)
demo.launch(
    server_name="0.0.0.0",
    server_port=int(os.environ.get("PORT", 7860)),
    debug=False
)