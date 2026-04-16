import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import { 
  MessageSquare, 
  Terminal as TerminalIcon, 
  Plus, 
  Send, 
  Settings, 
  ChevronRight, 
  ChevronLeft,
  Search,
  Download,
  Activity,
  User,
  Bot,
  Hammer,
  X,
  Maximize2,
  Minimize2
} from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';

const API_BASE = 'http://localhost:8000';

function App() {
  const [chats, setChats] = useState([]);
  const [currentId, setCurrentId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [terminalOpen, setTerminalOpen] = useState(false);
  const [terminalLog, setTerminalLog] = useState('');
  const [model, setModel] = useState('gemma4:e4b');
  const [provider, setProvider] = useState('Ollama (Local)');
  
  const scrollRef = useRef(null);

  useEffect(() => {
    fetchChats();
  }, []);

  useEffect(() => {
    if (currentId) fetchChatDetail(currentId);
  }, [currentId]);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages]);

  const fetchChats = async () => {
    try {
      const res = await axios.get(`${API_BASE}/chats`);
      setChats(res.data);
      if (res.data.length > 0 && !currentId) {
        setCurrentId(res.data[0].id);
      }
    } catch (err) {
      console.error("Error fetching chats", err);
    }
  };

  const fetchChatDetail = async (id) => {
    try {
      const res = await axios.get(`${API_BASE}/chats/${id}`);
      setMessages(res.data.messages);
      setModel(res.data.model || 'gemma4:e4b');
      setProvider(res.data.provider || 'Ollama (Local)');
    } catch (err) {
      console.error("Error fetching chat detail", err);
    }
  };

  const handleSendMessage = async () => {
    if (!input.trim() || loading) return;
    
    const userMsg = { role: 'user', content: input };
    setMessages([...messages, userMsg]);
    setInput('');
    setLoading(true);

    try {
      const res = await axios.post(`${API_BASE}/chats/${currentId}/message`, {
        question: input,
        model: model,
        provider: provider
      });
      
      setMessages(prev => [...prev, res.data]);
      if (res.data.result) {
        setTerminalLog(res.data.result);
        setTerminalOpen(true);
      }
    } catch (err) {
      console.error("Error sending message", err);
      setMessages(prev => [...prev, { role: 'assistant', content: "Error de conexión con el servidor." }]);
    } finally {
      setLoading(false);
      fetchChats(); // Refresh title if new
    }
  };

  const startNewChat = () => {
    const newId = crypto.randomUUID();
    setChats([{ id: newId, title: 'Nuevo chat' }, ...chats]);
    setCurrentId(newId);
    setMessages([]);
  };

  return (
    <div className="flex h-screen bg-slate-950 text-slate-100 overflow-hidden font-sans">
      {/* SIDEBAR */}
      <motion.aside 
        initial={false}
        animate={{ width: sidebarOpen ? 300 : 0, opacity: sidebarOpen ? 1 : 0 }}
        className="glass border-r border-white/5 flex flex-col z-20"
      >
        <div className="p-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl overflow-hidden border border-white/10 shadow-lg shadow-indigo-500/20">
              <img src="/logo.png" alt="Abigail Logo" className="w-full h-full object-cover" />
            </div>
            <span className="font-bold text-xl tracking-tight bg-clip-text text-transparent bg-gradient-to-r from-white to-slate-400">Abigail AI</span>
          </div>
        </div>

        <div className="p-4">
          <button 
            onClick={startNewChat}
            className="w-full py-2.5 px-4 bg-indigo-600 hover:bg-indigo-500 transition-all rounded-xl flex items-center justify-center gap-2 font-semibold text-sm shadow-lg shadow-indigo-600/20"
          >
            <Plus size={18} /> Nuevo Proyecto
          </button>
        </div>

        <div className="flex-1 overflow-y-auto px-4 py-2 space-y-1">
          <div className="text-[10px] uppercase tracking-widest text-slate-500 font-bold mb-3 px-2">Historial Reciente</div>
          {chats.map(chat => (
            <button
              key={chat.id}
              onClick={() => setCurrentId(chat.id)}
              className={`w-full text-left p-3 rounded-xl flex items-center gap-3 transition-all group ${currentId === chat.id ? 'bg-white/10 text-white' : 'hover:bg-white/5 text-slate-400'}`}
            >
              <MessageSquare size={16} className={currentId === chat.id ? 'text-indigo-400' : 'text-slate-600 group-hover:text-slate-400'} />
              <span className="truncate text-sm font-medium">{chat.title}</span>
            </button>
          ))}
        </div>

        <div className="p-4 border-t border-white/5 space-y-4">
          <div className="space-y-2">
            <label className="text-[10px] uppercase font-bold text-slate-500">Inteligencia</label>
            <select 
              value={model}
              onChange={(e) => setModel(e.target.value)}
              className="w-full bg-slate-900 border border-white/10 p-2 rounded-lg text-xs outline-none focus:border-indigo-500 transition-colors"
            >
              <option value="gemma4:e4b">Gemma 4 (Super Intelligent)</option>
              <option value="qwen2.5-coder:7b">Qwen 2.5 Coder</option>
              <option value="llama3">Llama 3</option>
            </select>
          </div>
        </div>
      </motion.aside>

      {/* MAIN CHAT AREA */}
      <main className="flex-1 flex flex-col relative min-w-0">
        <header className="h-16 border-b border-white/5 flex items-center justify-between px-6 glass z-10">
          <div className="flex items-center gap-4">
            <button 
              onClick={() => setSidebarOpen(!sidebarOpen)}
              className="p-2 hover:bg-white/5 rounded-lg transition-colors text-slate-400"
            >
              {sidebarOpen ? <ChevronLeft size={20} /> : <ChevronRight size={20} />}
            </button>
            <h2 className="font-semibold text-slate-200">
              {chats.find(c => c.id === currentId)?.title || 'Explorador'}
            </h2>
          </div>
          
          <div className="flex items-center gap-2">
            <div className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 text-[10px] font-bold uppercase tracking-wider">
              <div className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" />
              Sistema Online
            </div>
            <button 
              onClick={() => setTerminalOpen(!terminalOpen)}
              className={`p-2 rounded-lg transition-all ${terminalOpen ? 'bg-indigo-600 text-whiteShadow-lg shadow-indigo-500/30' : 'hover:bg-white/5 text-slate-400'}`}
            >
              <TerminalIcon size={20} />
            </button>
          </div>
        </header>

        {/* MESSAGES */}
        <div ref={scrollRef} className="flex-1 overflow-y-auto p-6 space-y-6 scroll-smooth">
          {messages.length === 0 && (
            <div className="h-full flex flex-col items-center justify-center text-center space-y-4">
              <div className="w-16 h-16 rounded-2xl bg-slate-900 flex items-center justify-center border border-white/5 shadow-2xl">
                <Bot size={32} className="text-indigo-500" />
              </div>
              <div className="max-w-md">
                <h1 className="text-2xl font-bold text-white mb-2">¿Qué vamos a construir hoy?</h1>
                <p className="text-slate-400 text-sm">Puedo crear Excels, buscar archivos en tu escritorio o generar imágenes. Solo dime qué necesitas.</p>
              </div>
            </div>
          )}
          
          {messages.map((msg, i) => (
            <motion.div 
              key={i}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
            >
              <div className={`flex gap-4 max-w-[85%] ${msg.role === 'user' ? 'flex-row-reverse' : 'flex-row'}`}>
                <div className={`w-8 h-8 rounded-lg flex-shrink-0 flex items-center justify-center border ${msg.role === 'user' ? 'bg-slate-800 border-white/10' : 'bg-indigo-600 border-indigo-400'}`}>
                  {msg.role === 'user' ? <User size={16} /> : <Bot size={16} />}
                </div>
                <div className="space-y-4">
                  <div className={`p-4 rounded-2xl text-sm leading-relaxed shadow-sm ${msg.role === 'user' ? 'bg-white text-slate-900 rounded-tr-none' : 'bg-slate-900/80 border border-white/5 rounded-tl-none'}`}>
                    {/* El contenido se puede procesar para quitar bloques de acción si se desea manual, 
                        o el backend ya lo entrega limpio */}
                    {msg.content.replace(/\[EJECUTAR_ACCION\].*?```python.*?```/gs, '').trim()}
                  </div>
                  
                  {msg.result && (
                    <div className="rounded-xl terminal-crt p-4 border border-white/10 shadow-xl overflow-hidden">
                      <div className="flex items-center gap-2 mb-3 text-[10px] font-bold uppercase tracking-widest text-slate-500">
                        <Activity size={12} className="text-emerald-500" />
                        Resultado de Ejecución Real
                      </div>
                      <pre className="text-emerald-400 font-mono text-xs overflow-x-auto whitespace-pre-wrap leading-relaxed">
                        {msg.result}
                        <span className="cursor-blink">_</span>
                      </pre>
                    </div>
                  )}
                </div>
              </div>
            </motion.div>
          ))}
          {loading && (
             <div className="flex justify-start">
               <div className="flex gap-4 items-center">
                 <div className="w-8 h-8 rounded-lg bg-indigo-600 flex items-center justify-center animate-pulse">
                   <Bot size={16} />
                 </div>
                 <div className="flex gap-1">
                   <div className="w-1.5 h-1.5 rounded-full bg-slate-600 animate-bounce" style={{animationDelay: '0s'}} />
                   <div className="w-1.5 h-1.5 rounded-full bg-slate-600 animate-bounce" style={{animationDelay: '0.2s'}} />
                   <div className="w-1.5 h-1.5 rounded-full bg-slate-600 animate-bounce" style={{animationDelay: '0.4s'}} />
                 </div>
               </div>
             </div>
          )}
        </div>

        {/* INPUT */}
        <div className="p-6">
          <div className="max-w-4xl mx-auto relative group">
            <div className="absolute -inset-0.5 bg-gradient-to-r from-indigo-500 to-purple-600 rounded-2xl blur opacity-20 group-focus-within:opacity-40 transition duration-1000"></div>
            <div className="relative flex items-center bg-slate-900 border border-white/10 rounded-2xl p-2 pl-4 shadow-2xl">
              <input 
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleSendMessage()}
                placeholder="Pregúntame algo..."
                className="flex-1 bg-transparent border-none outline-none text-sm py-2"
              />
              <button 
                onClick={handleSendMessage}
                disabled={loading}
                className="p-3 bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 transition-all rounded-xl shadow-lg shadow-indigo-600/20"
              >
                <Send size={18} />
              </button>
            </div>
          </div>
          <p className="text-[10px] text-center text-slate-600 mt-4 uppercase tracking-widest font-bold">
            Abigail Agent OS :: v2.5.0
          </p>
        </div>

        {/* TERMINAL OVERLAY */}
        <AnimatePresence>
          {terminalOpen && (
            <motion.div 
              initial={{ y: 500, opacity: 0 }}
              animate={{ y: 0, opacity: 1 }}
              exit={{ y: 500, opacity: 0 }}
              className="absolute bottom-6 right-6 w-[600px] h-[400px] z-50 rounded-2xl overflow-hidden glass shadow-2xl shadow-black/50 border border-white/10 flex flex-col"
            >
              <div className="h-10 bg-slate-900 flex items-center justify-between px-4 border-b border-white/5">
                <div className="flex items-center gap-2 text-[10px] font-bold uppercase text-slate-400">
                  <TerminalIcon size={14} className="text-indigo-400" />
                  Terminal de Actividad
                </div>
                <div className="flex items-center gap-2">
                   <button onClick={() => setTerminalOpen(false)} className="p-1 hover:bg-white/5 rounded transition-colors">
                     <Minimize2 size={14} className="text-slate-500" />
                   </button>
                   <button onClick={() => setTerminalOpen(false)} className="p-1 hover:bg-red-500/20 rounded transition-colors group">
                     <X size={14} className="text-slate-500 group-hover:text-red-500" />
                   </button>
                </div>
              </div>
              <div className="flex-1 bg-black p-4 font-mono text-xs text-emerald-500 overflow-y-auto terminal-crt">
                <div className="mb-2 text-slate-500">[SYSTEM] Iniciando kernel de comunicación... OK</div>
                <div className="mb-2 text-slate-500">[LOG] Conexión establecida con el agente.</div>
                <div className="text-emerald-400 whitespace-pre-wrap">
                  {terminalLog || "Esperando actividad..."}
                  <span className="cursor-blink">_</span>
                </div>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </main>
    </div>
  );
}

export default App;
