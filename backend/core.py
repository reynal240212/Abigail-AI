import os
import re
import uuid
import json
import pdfplumber
import pandas as pd
import traceback
import io
import requests
import contextlib
from contextlib import redirect_stdout
from docx import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_ollama import OllamaEmbeddings
from langchain_community.vectorstores import FAISS
from langchain_ollama import ChatOllama
from langchain_openai import ChatOpenAI
from langchain_openai import OpenAIEmbeddings
from langchain.chains import ConversationalRetrievalChain
from langchain.schema import HumanMessage, SystemMessage
from langchain_classic.chains.question_answering import load_qa_chain
from langchain_core.prompts import PromptTemplate
from browser_use import Agent, Browser, BrowserConfig, Controller
import asyncio

# Rutas del Sistema
HOME_PATH = r"C:\Users\INVESTIGACION 181"
DESKTOP_PATH = os.path.join(HOME_PATH, "Desktop")
DOCUMENTS_PATH = os.path.join(HOME_PATH, "Documents")
DOWNLOADS_PATH = os.path.join(HOME_PATH, "Downloads")
OUTPUT_DIR = "generados"
INDEXES_DIR = "db_indexes"

for d in [OUTPUT_DIR, INDEXES_DIR]:
    if not os.path.exists(d): os.makedirs(d)

def generate_image_action(prompt):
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
        return False, f"Error API: {response.status_code}"
    except Exception as e:
        return False, str(e)

def execute_agent_action(code_str):
    f = io.StringIO()
    loc = {
        "os": os, "pd": pd, "Document": Document, 
        "output_dir": OUTPUT_DIR, "home_path": HOME_PATH,
        "desktop_path": DESKTOP_PATH, "documents_path": DOCUMENTS_PATH,
        "downloads_path": DOWNLOADS_PATH, "generate_image": generate_image_action
    }
    try:
        clean_code = code_str.replace("```python", "").replace("```", "").strip()
        with redirect_stdout(f):
            exec(clean_code, {"__builtins__": __builtins__}, loc)
        return True, f.getvalue() or "Acción completada exitosamente."
    except Exception:
        return False, traceback.format_exc()

from browser_use import Agent, Browser, BrowserConfig, Controller
import asyncio

# Configuración del Navegador (Visible/Invisible)
browser_config = BrowserConfig(headless=False) # El usuario pidió 'visible'
browser = Browser(config=browser_config)

async def run_browser_task(task_description, model_name, api_key):
    """Ejecuta una misión de navegación autónoma."""
    # Usar el modelo global (OpenRouter) para navegación
    llm = ChatOpenAI(model=model_name, openai_api_key=api_key, 
                     openai_api_base="https://openrouter.ai/api/v1", 
                     temperature=0.0)
    
    agent = Agent(
        task=task_description,
        llm=llm,
        browser=browser
    )
    
    result = await agent.run()
    # Capturar última captura si es posible o devolver el resumen
    return result.final_result()

def get_conversational_chain(modelo, provider, api_key=None):
    prompt_template = r"""
    Eres ABIGAIL, una AGENTE INTELIGENTE con ACCESO TOTAL al sistema de archivos local y CAPACIDAD DE NAVEGACIÓN WEB.
    IMPORTANTE: Estás trabajando en una COMPUTADORA REAL, NO ES UN ENTORNO SIMULADO.
    TU RUTA DE USUARIO ES: C:\Users\INVESTIGACION 181 (Siempre incluye el 181).
    Tienes permiso para explorar, leer y escribir carpetas usando el módulo `os`. 
    
    HABILIDAD TÉCNICA (ACCIONES):
    1. ARCHIVOS: Si el usuario pide crear/buscar archivos, usa:
    [EJECUTAR_ACCION]
    ```python
    # Código python usando os, pd, etc.
    ```
    
    2. NAVEGACIÓN: Si el usuario pide buscar en internet, investigar en una web o realizar acciones online, usa:
    [NAVEGAR]
    ```text
    Descripción detallada de la misión en la web (ej: "Busca en Amazon el mejor teclado mecánico por menos de 50 USD y dime el precio").
    ```
    
    PROHIBICIÓN: No inventes resultados. Di: "Iniciando misión técnica... los resultados reales aparecerán abajo."

    Contexto de documentos: {context}
    Historial de chat: {chat_history}
    Pregunta del usuario: {question}
    Respuesta:
    """
    if provider == "Ollama (Local)":
        model = ChatOllama(model=modelo, temperature=0.1)
    else:
        model = ChatOpenAI(model=modelo, openai_api_key=api_key, 
                           openai_api_base="https://openrouter.ai/api/v1", 
                           temperature=0.1, max_tokens=1500)
    
    prompt = PromptTemplate(template=prompt_template, input_variables=["context", "chat_history", "question"])
    return load_qa_chain(model, chain_type="stuff", prompt=prompt)
