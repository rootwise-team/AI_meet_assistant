import React, { useState, useEffect, useRef } from 'react';
import { Protocol, ChatMessage } from '../types';
import { botApi } from '../services/botApiService';
import { IconSend, IconBrain, IconSparkles } from './Icons';

export const ChatView: React.FC = () => {
  const [protocols, setProtocols] = useState<Protocol[]>([]);
  const [selectedProtocol, setSelectedProtocol] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([
    { id: '1', role: 'model', text: 'Выберите запись из списка, чтобы начать задавать вопросы.' }
  ]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [loadingProtocols, setLoadingProtocols] = useState(true);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const fetchProtocols = async () => {
      try {
        const data = await botApi.listProtocols();
        const withTranscription = data.filter(p => p.has_transcription);
        setProtocols(withTranscription);
      } catch (e) {
        console.error('Failed to fetch protocols:', e);
      } finally {
        setLoadingProtocols(false);
      }
    };
    fetchProtocols();
  }, []);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const handleProtocolChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const value = e.target.value;
    setSelectedProtocol(value || null);
    if (value) {
      const protocol = protocols.find(p => p.id === value);
      setMessages([
        { id: '1', role: 'model', text: `Готов отвечать на вопросы по записи "${protocol?.title || value}". Что вас интересует?` }
      ]);
    } else {
      setMessages([
        { id: '1', role: 'model', text: 'Выберите запись из списка, чтобы начать задавать вопросы.' }
      ]);
    }
  };

  const handleSend = async () => {
    if (!input.trim() || isLoading || !selectedProtocol) return;

    const userMsg: ChatMessage = {
      id: Date.now().toString(),
      role: 'user',
      text: input
    };

    setMessages(prev => [...prev, userMsg]);
    setInput('');
    setIsLoading(true);

    try {
      const answer = await botApi.askQuestion(selectedProtocol, userMsg.text);
      const botMsg: ChatMessage = {
        id: (Date.now() + 1).toString(),
        role: 'model',
        text: answer
      };
      setMessages(prev => [...prev, botMsg]);
    } catch (e) {
      const errorMsg: ChatMessage = {
        id: (Date.now() + 1).toString(),
        role: 'model',
        text: `Ошибка: ${e instanceof Error ? e.message : 'Не удалось получить ответ'}`
      };
      setMessages(prev => [...prev, errorMsg]);
    }

    setIsLoading(false);
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div className="h-full flex flex-col max-w-5xl mx-auto p-4 md:p-8">
      <header className="flex-none mb-6 border-b border-white/5 pb-4">
        <div className="flex items-center justify-between">
          <h2 className="text-2xl font-semibold text-white flex items-center gap-3">
            <div className="p-2 bg-indigo-500/20 rounded-lg">
              <IconBrain className="text-indigo-400" />
            </div>
            Ассистент
          </h2>
          <select
            value={selectedProtocol || ''}
            onChange={handleProtocolChange}
            disabled={loadingProtocols}
            className="bg-zinc-800 border border-zinc-700 rounded-xl px-4 py-2 text-white text-sm outline-none focus:border-indigo-500 transition-colors min-w-[200px]"
          >
            <option value="">
              {loadingProtocols ? 'Загрузка...' : 'Выберите запись...'}
            </option>
            {protocols.map(p => (
              <option key={p.id} value={p.id}>
                {p.title} - {p.date}
              </option>
            ))}
          </select>
        </div>
        <p className="text-zinc-500 mt-1 ml-12 text-sm">Задавайте вопросы по содержанию встречи</p>
      </header>

      {/* Messages Area */}
      <div className="flex-1 overflow-y-auto space-y-6 pr-2 -mr-2">
        {messages.map((msg) => (
          <div
            key={msg.id}
            className={`flex w-full ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
          >
            <div
              className={`max-w-[85%] md:max-w-[70%] rounded-2xl p-6 ${
                msg.role === 'user'
                  ? 'bg-zinc-800 text-white rounded-br-none border border-zinc-700'
                  : 'glass-panel text-zinc-200 rounded-bl-none shadow-lg'
              }`}
            >
              {msg.role === 'model' && (
                <div className="flex items-center gap-2 mb-3 text-xs font-semibold tracking-wider text-indigo-400 uppercase">
                  <IconSparkles size={12} />
                  AI Analysis
                </div>
              )}
              <div className="prose prose-invert prose-sm leading-relaxed whitespace-pre-wrap">
                {msg.text}
              </div>
            </div>
          </div>
        ))}
        {isLoading && (
          <div className="flex justify-start">
            <div className="glass-panel px-6 py-4 rounded-2xl rounded-bl-none flex items-center gap-2">
              <div className="w-2 h-2 bg-indigo-400 rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
              <div className="w-2 h-2 bg-indigo-400 rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
              <div className="w-2 h-2 bg-indigo-400 rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
            </div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Input Area */}
      <div className="flex-none mt-6 relative z-20">
        <div className="relative glass-input rounded-2xl p-1 flex items-end shadow-2xl">
          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={selectedProtocol ? "Задайте вопрос по содержанию встречи..." : "Сначала выберите запись..."}
            disabled={!selectedProtocol}
            className="w-full bg-transparent border-none text-white p-4 max-h-40 min-h-[60px] resize-none outline-none placeholder-zinc-600 custom-scrollbar disabled:opacity-50"
            rows={1}
          />
          <button
            onClick={handleSend}
            disabled={!input.trim() || isLoading || !selectedProtocol}
            className={`m-2 p-3 rounded-xl transition-all duration-300 ${
              input.trim() && selectedProtocol
                ? 'bg-white text-black hover:bg-indigo-50 hover:scale-105 shadow-[0_0_15px_rgba(255,255,255,0.3)]'
                : 'bg-zinc-800 text-zinc-600'
            }`}
          >
            <IconSend size={20} />
          </button>
        </div>
        <div className="text-center mt-3 text-xs text-zinc-600">
          Искусственный интеллект может допускать ошибки. Проверяйте важную информацию.
        </div>
      </div>
    </div>
  );
};
