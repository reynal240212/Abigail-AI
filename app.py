import streamlit as st
import os
import re
import json
import uuid
import pdfplumber
import pandas as pd
import sys
from docx import Document
import requests
import traceback
import io
from contextlib import redirect_stdout
from io import BytesIO
from dotenv import load_dotenv

from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_ollama import OllamaEmbeddings
from langchain_community.vectorstores import FAISS
from langchain_ollama import ChatOllama
from langchain_openai import ChatOpenAI
from langchain_classic.chains.question_answering import load_qa_chain
from langchain_core.prompts import PromptTemplate
from langchain_core.callbacks import BaseCallbackHandler

# Cargar variables de entorno
load_dotenv()
OR_API_KEY = os.getenv("OPENROUTER_API_KEY")

st.set_page_config(page_title="Agente Constructor", page_icon="🏗️", layout="wide", initial_sidebar_state="expanded")

# --- ESTILOS PREMIUM ---
st.markdown("""
<script src="https://cdn.tailwindcss.com"></script>
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;600;700&family=Outfit:wght@400;700&display=swap');
    :root { --bg-primary: #0f172a; --bg-secondary: #1e293b; --accent: #6366f1; }
    .stApp { background-color: var(--bg-primary); color: #f8fafc; font-family: 'Inter', sans-serif; }
    [data-testid="stSidebar"] { background-color: #111827 !important; border-right: 1px solid rgba(255, 255, 255, 0.1) !important; }
    .stButton > button { background: linear-gradient(135deg, #6366f1, #a855f7) !important; color: white !important; border-radius: 0.75rem !important; }
    .stChatMessage { background-color: rgba(30, 41, 59, 0.6) !important; border-radius: 1rem !important; }
    div[data-testid="stStatus"] { background-color: #1e293b !important; border-radius: 1rem !important; }
    /* Estilo de Terminal Retro */
    .terminal-header { background-color: #334155; color: #f8fafc; padding: 5px 15px; border-radius: 8px 8px 0 0; font-family: 'Courier New', monospace; font-size: 0.8rem; border: 1px solid rgba(255,255,255,0.1); }
    .terminal-body { background-color: #000000; color: #10b981; padding: 15px; border-radius: 0 0 8px 8px; font-family: 'Courier New', monospace; font-size: 0.9rem; border: 1px solid rgba(255,255,255,0.1); border-top: none; }
</style>
""", unsafe_allow_html=True)

# --- CONFIGURACION ---
CHATS_FILE = "chats.json"
INDEXES_DIR = "db_indexes"
OUTPUT_DIR = "generados"
for d in [INDEXES_DIR, OUTPUT_DIR]:
    if not os.path.exists(d): os.makedirs(d)

# Rutas del Sistema
HOME_PATH = r"C:\Users\INVESTIGACION 181"
DESKTOP_PATH = os.path.join(HOME_PATH, "Desktop")
DOCUMENTS_PATH = os.path.join(HOME_PATH, "Documents")
DOWNLOADS_PATH = os.path.join(HOME_PATH, "Downloads")
# Asegurar que existan
for p in [DESKTOP_PATH, DOCUMENTS_PATH, DOWNLOADS_PATH]:
    if not os.path.exists(p): os.makedirs(p, exist_ok=True)

def load_chats():
    if os.path.exists(CHATS_FILE):
        with open(CHATS_FILE, "r", encoding="utf-8") as f: return json.load(f)
    return {}

def save_chats(chats_dict):
    with open(CHATS_FILE, "w", encoding="utf-8") as f: json.dump(chats_dict, f, indent=4)

def clean_action_blocks(text):
    """Elimina el bloque [EJECUTAR_ACCION] y su código para dejar el chat limpio."""
    return re.sub(r"\[EJECUTAR_ACCION\].*?(?:\n|$)", "", text, flags=re.DOTALL).strip()

def to_excel(messages):
    df = pd.DataFrame(messages)
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='ChatHistory')
    return output.getvalue()

def generate_image_action(prompt):
    """Genera una imagen usando Pollinations.ai y la guarda en el output_dir."""
    try:
        sanitized_prompt = requests.utils.quote(prompt)
        url = f"https://image.pollinations.ai/prompt/{sanitized_prompt}?width=1024&height=1024&nologo=true"
        response = requests.get(url)
        if response.status_code == 200:
            filename = f"img_{uuid.uuid4().hex[:8]}.png"
            filepath = os.path.join(OUTPUT_DIR, filename)
            with open(filepath, "wb") as f:
                f.write(response.content)
            return True, filename
        return False, f"Error de API: {response.status_code}"
    except Exception as e:
        return False, str(e)

# --- MOTOR DE ACCIONES (INTERPRETE) ---
def execute_agent_action(code_str):
    """Ejecuta código generado por la IA y CAPTURA la salida (print)."""
    # Capture stdout
    f = io.StringIO()
    
    # Variables permitidas para la IA
    loc = {
        "os": os,
        "pd": pd, 
        "Document": Document, 
        "output_dir": OUTPUT_DIR,
        "home_path": HOME_PATH,
        "desktop_path": DESKTOP_PATH,
        "documents_path": DOCUMENTS_PATH,
        "downloads_path": DOWNLOADS_PATH,
        "generate_image": generate_image_action
    }
    try:
        # Limpiar tags si vienen en el string
        clean_code = code_str.replace("```python", "").replace("```", "").strip()
        
        with redirect_stdout(f):
            exec(clean_code, {"__builtins__": __builtins__}, loc)
        
        output = f.getvalue() or "Acción completada exitosamente (sin salida de texto)."
        return True, output
    except Exception:
        # Devolver el error formateado (traceback)
        return False, traceback.format_exc()

# --- INICIALIZACIÓN ---
if "chats" not in st.session_state: 
    st.session_state.chats = load_chats()

if not st.session_state.chats:
    new_id = str(uuid.uuid4())
    st.session_state.chats[new_id] = {"title": "Nuevo chat", "messages": [], "processed_files": [], "provider": "Ollama (Local)", "model": "llama3"}
    st.session_state.current_chat_id = new_id

if "current_chat_id" not in st.session_state:
    st.session_state.current_chat_id = list(st.session_state.chats.keys())[-1]

current_id = st.session_state.current_chat_id
current_chat = st.session_state.chats[current_id]
faiss_db_path = os.path.join(INDEXES_DIR, f"faiss_{current_id}")

# --- SIDEBAR ---
with st.sidebar:
    st.header("🏗️ Agente Constructor")
    provider = st.radio("Cerebro:", ["Ollama (Local)", "OpenRouter (Global)"], 
                        index=0 if current_chat.get("provider") == "Ollama (Local)" else 1)
    current_chat["provider"] = provider
    
    if provider == "Ollama (Local)":
        model_options_local = {
            "Gemma 4 (E4B - Intel. Google)": "gemma4:e4b",
            "Qwen 2.5 Coder (7B - Escritor)": "qwen2.5-coder:7b",
            "Llama 3 (Original)": "llama3"
        }
        sel_local = st.selectbox("Elegir:", list(model_options_local.keys()), 
                                 index=0 if current_chat.get("model") in ["gemma4:e4b", "llama3", "qwen2.5-coder:7b"] else 0)
        modelo = model_options_local[sel_local]
        st.info("💡 **Tip**: Si usas Gemma 4 y falla, asegúrate de tener Ollama actualizado a la última versión.")
    else:
        model_options = {
            "Big Pickle (405B Free)": "nousresearch/hermes-3-llama-3.1-405b:free",
            "MiniMax M2.5 Free": "minimax/minimax-m2.5:free",
            "Nemotron 3 Super Free": "nvidia/nemotron-3-super-120b-a12b:free",
            "Google Gemini Flash": "google/gemini-flash-1.5-8b:free",
            "Llama 3.1 8B (Estable)": "meta-llama/llama-3.1-8b-instruct:free"
        }
        sel = st.selectbox("Elegir:", list(model_options.keys()))
        modelo = model_options[sel]
        
    current_chat["model"] = modelo
    st.divider()
    
    if st.button("➕ Nuevo chat", use_container_width=True):
        new_id = str(uuid.uuid4())
        st.session_state.chats[new_id] = {"title": "Nuevo chat", "messages": [], "processed_files": [], "provider": "Ollama (Local)", "model": "llama3"}
        st.session_state.current_chat_id = new_id
        save_chats(st.session_state.chats)
        st.rerun()

    st.subheader("💬 Historial")
    for cid, cdata in reversed(list(st.session_state.chats.items())):
        if st.button(f"{'◉' if cid==current_id else '○'} {cdata['title']}", key=f"b_{cid}", use_container_width=True):
            st.session_state.current_chat_id = cid
            st.rerun()

    st.divider()
    if current_chat["messages"]:
        st.download_button("📥 Exportar Chat", data=to_excel(current_chat["messages"]), file_name="chat.xlsx", use_container_width=True)

# --- EXTRACTOR ---
def extract_text_from_file(ufile):
    ext = ufile.name.split(".")[-1].lower()
    text = ""
    try:
        if ext == "pdf":
            with pdfplumber.open(ufile) as pdf:
                for page in pdf.pages: text += (page.extract_text() or "") + "\n"
        elif ext == "docx":
            doc = Document(ufile)
            for p in doc.paragraphs: text += p.text + "\n"
        elif ext in ["csv", "xlsx"]:
            df = pd.read_csv(ufile) if ext=="csv" else pd.read_excel(ufile)
            text = df.to_markdown(index=False)
        elif ext == "txt":
            text = ufile.read().decode("utf-8")
    except Exception as e: st.error(f"Error: {e}")
    return text

# --- HANDLER DE STREAMING ---
class StreamHandler(BaseCallbackHandler):
    def __init__(self, container, initial_text=""):
        self.container = container
        self.text = initial_text

    def on_llm_new_token(self, token: str, **kwargs) -> None:
        self.text += token
        self.container.markdown(self.text + "▌")

# --- CORE RAG & AGENT ---
def get_conversational_chain(modelo, provider, stream_handler=None):
    prompt_template = r"""
    Eres un AGENTE CONSTRUCTOR DE ARCHIVOS con ACCESO TOTAL al sistema de archivos local.
    
    IMPORTANTE: Estás trabajando en una COMPUTADORA REAL, NO ES UN ENTORNO SIMULADO.
    TU RUTA DE USUARIO ES: C:\Users\INVESTIGACION 181 (Siempre incluye el 181).
    Tienes permiso para explorar, leer y escribir carpetas usando el módulo `os`. 
    NUNCA uses la palabra "simulada" o "ejemplo" en tu código. Usa la REALIDAD.
    Si el usuario te pide buscar algo, USA EL CÓDIGO PYTHON para descubrirlo.
    
    HABILIDAD TÉCNICA (ACCIONES):
    Si el usuario te pide crear un archivo, imagen o EXPLORAR carpetas, DEBES incluir este bloque:
    [EJECUTAR_ACCION]
    ```python
    # IMPORTANTE: No inventes resultados. Usa print() para mostrar la realidad.
    # USA SIEMPRE la variable 'home_path' proporcionada.
    ```
    
    PROHIBICIÓN: No inventes listas de archivos. Di: "Iniciando escaneo técnico... los resultados reales aparecerán abajo."
    
    Contexto de documentos: {context}
    Historial de chat: {chat_history}
    Pregunta del usuario: {question}
    
    Respuesta:
    """
    callbacks = [stream_handler] if stream_handler else []
    if provider == "Ollama (Local)":
        model = ChatOllama(model=modelo, temperature=0.1, callbacks=callbacks)
    else:
        model = ChatOpenAI(model=modelo, openai_api_key=OR_API_KEY, openai_api_base="https://openrouter.ai/api/v1", 
                           temperature=0.1, max_tokens=1500, streaming=True, callbacks=callbacks)
    
    prompt = PromptTemplate(template=prompt_template, input_variables=["context", "chat_history", "question"])
    return load_qa_chain(model, chain_type="stuff", prompt=prompt)

# --- UI CHAT ---
st.title(f"🏢 {current_chat['title']}")

# Renderizar historial
for m in current_chat["messages"]:
    with st.chat_message(m["role"]):
        content = m["content"]
        if m["role"] == "assistant":
            content = clean_action_blocks(content)
        st.markdown(content)
        # Mostrar resultado real persistente si existe
        if "result" in m and m["result"]:
            st.markdown("**Resultado Real Guardado:**")
            st.code(m["result"], language="text")

if p_data := st.chat_input("Dime qué construir...", accept_file="multiple", file_type=["pdf", "docx", "txt", "xlsx", "csv"]):
    u_question = getattr(p_data, "text", "")
    u_files = p_data["files"] if "files" in p_data else []
    
    if current_chat["title"] == "Nuevo chat" and u_question:
        current_chat["title"] = u_question[:30]
        save_chats(st.session_state.chats)
        st.rerun()

    current_chat["messages"].append({"role": "user", "content": u_question or "Archivo(s) adjunto(s)"})
    save_chats(st.session_state.chats)
    with st.chat_message("user"): st.markdown(u_question or "📁 Archivos adjuntos")

    with st.chat_message("assistant"):
        # 0. Preparar consola y placeholder de respuesta
        console_placeholder = st.empty()
        def log_to_console(msg, type="DEBUG"):
            console_placeholder.markdown(f"""
            <div class="terminal-header">CONSOLE :: ACTIVITY LOG</div>
            <div class="terminal-body">
                <span style="color: #6366f1;">[{type}]</span> {msg}<br>
                <span style="color: #6366f1;">[SYSTEM]</span> Iniciando secuencia...
            </div>
            """, unsafe_allow_html=True)

        log_to_console("Esperando respuesta del cerebro...", "WAIT")
        
        # 1. Procesar archivos
        if u_files:
            log_to_console(f"Procesando {len(u_files)} archivos...", "RAG")
            with st.status("🛠️ Procesando conocimiento...", expanded=False):
                raw = ""
                for f in u_files: raw += extract_text_from_file(f)
                chunks = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=100).split_text(raw)
                vector_store = FAISS.from_texts(chunks, embedding=OllamaEmbeddings(model="nomic-embed-text"))
                vector_store.save_local(faiss_db_path)
                current_chat["processed_files"] = [f.name for f in u_files]
            log_to_console("Conocimiento indexado exitosamente.", "SUCCESS")

        # 2. Generar Respuesta
        try:
            log_to_console("Generando respuesta lógica...", "BRAIN")
            docs = []
            if os.path.exists(faiss_db_path):
                db = FAISS.load_local(faiss_db_path, OllamaEmbeddings(model="nomic-embed-text"), allow_dangerous_deserialization=True)
                docs = db.similarity_search(u_question)

            # Capturar archivos antes de la acción
            files_before = set(os.listdir(OUTPUT_DIR))
            
            stream_box = st.empty()
            handler = StreamHandler(stream_box)
            
            # BLOQUE DE SEGURIDAD PARA LLAMADA AL MODELO
            try:
                chain = get_conversational_chain(current_chat["model"], current_chat["provider"], handler)
                
                hist_str = ""
                for hm in current_chat["messages"][-5:]: hist_str += f"{hm['role']}: {hm['content']}\n"
                
                response = chain({"input_documents": docs, "question": u_question, "chat_history": hist_str}, return_only_outputs=True)
                final_text = response["output_text"]
                
                # Limpiar la respuesta visualmente en el chat
                stream_box.markdown(clean_action_blocks(final_text))
                
            except Exception as model_err:
                err_msg = str(model_err).lower()
                if "not found" in err_msg or "404" in err_msg or "412" in err_msg:
                    st.error(f"⚠️ **Error de Modelo**: El modelo '{current_chat['model']}' no está listo o requiere una versión más reciente de Ollama.")
                    st.info("👉 **Solución**: Actualiza Ollama en [ollama.com](https://ollama.com) o selecciona **'Qwen 2.5 Coder'** o **'Llama 3'** en la barra lateral.")
                    st.stop()
                else:
                    raise model_err # Re-lanzar si es otro tipo de error
            
            # 3. Detectar y Ejecutar Acciones
            if "[EJECUTAR_ACCION]" in final_text:
                action_blocks = re.findall(r"\[EJECUTAR_ACCION\]\s*```python\s*(.*?)\s*```", final_text, re.DOTALL)
                action_result = None
                
                for code in action_blocks:
                    with st.status("🛠️ Ejecutando acción...", expanded=True) as status:
                        log_to_console("Analizando bloque de código...", "EXEC")
                        st.markdown("**Terminal de Monitoreo:**")
                        st.code(code, language="python") 
                        
                        ok, msg = execute_agent_action(code)
                        if not ok: 
                            log_to_console("Fallo en la ejecución del script.", "ERROR")
                            st.error(f"❌ Error en ejecución:")
                            st.code(msg, language="text")
                            action_result = f"ERROR: {msg}"
                            status.update(label="❌ Error en construcción", state="error")
                        else:
                            log_to_console("Operación completada. Resultados en la terminal.", "SUCCESS")
                            st.markdown("**Resultado Real de la Exploración:**")
                            st.code(msg, language="text") 
                            action_result = msg
                            status.update(label="✅ Acción completada", state="complete")
                    
                    # Guardar respuesta con el resultado técnico capturado
                    current_chat["messages"].append({
                        "role": "assistant", 
                        "content": final_text,
                        "result": action_result
                    })
            else:
                log_to_console("Interacción finalizada.", "DONE")
                current_chat["messages"].append({"role": "assistant", "content": final_text})

            # Guardar en JSON siempre
            save_chats(st.session_state.chats)
            
            files_after = set(os.listdir(OUTPUT_DIR))
            new_files = files_after - files_before
            if new_files:
                st.success(f"✨ ¡He creado {len(new_files)} archivo(s) para ti!")
                for nf in new_files:
                    path = os.path.join(OUTPUT_DIR, nf)
                    with open(path, "rb") as f:
                        data = f.read()
                        
                    # Si es imagen, mostrarla
                    if nf.lower().endswith((".png", ".jpg", ".jpeg")):
                        st.image(data, caption=nf, use_container_width=True)
                        
                    st.download_button(label=f"💾 Descargar {nf}", data=data, file_name=nf, key=f"dl_{nf}_{uuid.uuid4()}")

            current_chat["messages"].append({"role": "assistant", "content": final_text})
            save_chats(st.session_state.chats)
            
        except Exception as e:
            st.error(f"❌ Error inesperado: {e}")
            if "ResponseError" in str(e):
                st.warning("Es probable que el modelo seleccionado no sea compatible con tu versión de Ollama.")
