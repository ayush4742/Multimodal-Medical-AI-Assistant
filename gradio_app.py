# if you dont use pipenv uncomment the following:
# from dotenv import load_dotenv
# load_dotenv()

# VoiceBot UI with Gradio

import os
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
        return (
            history,
            history,
            "",
            None,
            None
        )

    # -----------------------------
    # Doctor Engine
    # -----------------------------
    try:
        result = doctor_engine.run(
            patient_text=patient_text,
            audio_path=audio_filepath,
            image_path=image_filepath,
            system_prompt=system_prompt
        )
    except Exception as e:
        print(f"[DOCTOR ENGINE ERROR] {e}")
        user_msg = patient_text.strip() if patient_text else "[Voice Message]"
        history.append({"role": "user", "content": user_msg})
        history.append({
            "role": "assistant",
            "content": "Sorry, I encountered a temporary server issue while processing your request. Please try sending your message again."
        })
        return (
            history,
            history,
            "",
            None,
            None
        )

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
            "content": result.get("patient", patient_text or "")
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

    # -----------------------------
    # Return
    # -----------------------------
    return (
        history,
        history,
        "",
        audio_out,
        report_out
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
        None
    )


# -----------------------------
# ChatGPT Style UI (65% Width Centered, Zero Text Overflow)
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
    --radius-bubble: 14px;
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

/* Centered 65% Width & 100% Height Container */
.gradio-container {
    background: var(--bg-main) !important;
    color: var(--text-main) !important;
    width: 65% !important;
    max-width: 65% !important;
    min-height: 100vh !important;
    margin: 0 auto !important;
    padding: 8px 14px !important;
    border-left: 1px solid var(--border-color) !important;
    border-right: 1px solid var(--border-color) !important;
}

/* Top title */
#app-title h2 {
    font-size: 20px !important;
    font-weight: 700 !important;
    color: var(--text-main) !important;
    margin: 0 !important;
}

/* Sidebar */
#sidebar {
    background: var(--bg-sidebar) !important;
    border-right: 1px solid var(--border-color);
    padding: 12px 12px !important;
    min-height: calc(100vh - 20px) !important;
    display: flex !important;
    flex-direction: column !important;
    justify-content: flex-start !important;
}

#sidebar-logo {
    font-size: 16px !important;
    font-weight: 700;
    color: var(--text-main);
    margin-bottom: 12px !important;
}

/* Prevent "+ New Consultation" text wrapping/overflow */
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
    height: 38px !important;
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
    height: 36px !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
}

#doctor-voice-card {
    margin-top: 20px !important;
}

#medical-report-card {
    margin-top: 16px !important;
}

/* Header */
#header-row {
    border-bottom: 1px solid var(--border-color);
    padding: 6px 12px !important;
    align-items: center;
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
    font-size: 13.5px !important;
    font-weight: 600 !important;
    color: var(--text-main) !important;
    margin-bottom: 6px !important;
}

/* Voice + Image Row (Tall enough so Drop Image Here never clips/overlaps) */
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

/* Compact text inside Image dropzone so icon & labels don't overlap */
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

/* Sidebar Medical Report Box */
#medical-report-card .file-wrap,
#medical-report-card .file-preview,
#medical-report-card .file-upload {
    min-height: 150px !important;
    height: 150px !important;
}

/* ===========================
   Tablet & Mobile Responsive
=========================== */
@media (max-width: 1280px) {
    .gradio-container {
        width: 80% !important;
        max-width: 80% !important;
    }
}

@media (max-width: 1024px) {
    .gradio-container {
        width: 94% !important;
        max-width: 94% !important;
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
        min-height: auto !important;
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
    # Events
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
            medical_report
        ]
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
            medical_report
        ]
    )

    clear_btn.click(
        fn=clear_chat,
        outputs=[
            chatbot,
            chat_state,
            patient_text,
            doctor_voice,
            medical_report
        ]
    )

    new_consult_btn_visual.click(
        fn=clear_chat,
        outputs=[
            chatbot,
            chat_state,
            patient_text,
            doctor_voice,
            medical_report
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