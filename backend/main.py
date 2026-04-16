import os
import uuid
import json
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List, Optional
import core

app = FastAPI(title="Abigail AI API")

# Habilitar CORS para React
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

CHATS_FILE = "../chats.json"

def load_chats():
    if os.path.exists(CHATS_FILE):
        with open(CHATS_FILE, "r", encoding="utf-8") as f: return json.load(f)
    return {}

def save_chats(chats):
    with open(CHATS_FILE, "w", encoding="utf-8") as f: json.dump(chats, f, indent=4)

class Message(BaseModel):
    role: str
    content: str
    result: Optional[str] = None

class ChatRequest(BaseModel):
    question: str
    model: str
    provider: str
    api_key: Optional[str] = None

@app.get("/chats")
async def get_chats():
    chats = load_chats()
    return [{"id": k, "title": v["title"]} for k, v in chats.items()]

@app.get("/chats/{chat_id}")
async def get_chat_detail(chat_id: str):
    chats = load_chats()
    if chat_id not in chats:
        raise HTTPException(status_code=404, detail="Chat no encontrado")
    return chats[chat_id]

@app.post("/chats/{chat_id}/message")
async def send_message(chat_id: str, req: ChatRequest):
    chats = load_chats()
    if chat_id not in chats:
        # Crear chat si no existe
        chats[chat_id] = {"title": req.question[:30], "messages": [], "processed_files": [], "provider": req.provider, "model": req.model}
    
    chat = chats[chat_id]
    chat["messages"].append({"role": "user", "content": req.question})
    
    # 1. Preparar Contexto RAG
    docs = []
    faiss_db_path = os.path.join(core.INDEXES_DIR, f"faiss_{chat_id}")
    if os.path.exists(faiss_db_path):
        from langchain_ollama import OllamaEmbeddings
        from langchain_community.vectorstores import FAISS
        db = FAISS.load_local(faiss_db_path, OllamaEmbeddings(model="nomic-embed-text"), allow_dangerous_deserialization=True)
        docs = db.similarity_search(req.question)

    # 2. Generar Respuesta
    try:
        chain = core.get_conversational_chain(req.model, req.provider, req.api_key)
        hist_str = ""
        for hm in chat["messages"][-5:]: hist_str += f"{hm['role']}: {hm['content']}\n"
        
        response = chain({"input_documents": docs, "question": req.question, "chat_history": hist_str}, return_only_outputs=True)
        response_text = response["output_text"]
        
        # 3. Detectar Acciones
        import re
        
        # Detectar Acciones Técnicas
        if "[EJECUTAR_ACCION]" in response_text:
            code_blocks = re.findall(r"```python\n(.*?)\n```", response_text, re.DOTALL)
            if code_blocks:
                success, output = core.execute_agent_action(code_blocks[0])
                technical_result = f"\n\n[SUCCESS] Operación completada:\n{output}" if success else f"\n\n[ERROR] Error en script:\n{output}"
                response_text += technical_result

        # Detectar Misiones de Navegación
        if "[NAVEGAR]" in response_text:
            nav_tasks = re.findall(r"\[NAVEGAR\]\n```text\n(.*?)\n```", response_text, re.DOTALL)
            if nav_tasks:
                # Seleccionar modelo (preferiblemente global para navegación)
                model_to_use = "openai/gpt-4o" # O el preferido del usuario
                api_key = os.getenv("OPENROUTER_API_KEY")
                
                nav_result = await core.run_browser_task(nav_tasks[0], model_to_use, api_key)
                technical_result = f"\n\n[NAVEGACIÓN COMPLETADA] Resultado:\n{nav_result}"
                response_text += technical_result
        
        chat["messages"].append({
            "role": "assistant", 
            "content": response_text
        })
        save_chats(chats)
        
        return {
            "role": "assistant",
            "content": final_text,
            "result": action_result
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/images/{filename}")
async def get_image(filename: str):
    path = os.path.join(core.OUTPUT_DIR, filename)
    if os.path.exists(path):
        return FileResponse(path)
    raise HTTPException(status_code=404, detail="Archivo no encontrado")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
