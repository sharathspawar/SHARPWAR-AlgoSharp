import React, { useState } from 'react';
import { Send, Sparkles, MessageSquare, ShieldCheck, History } from 'lucide-react';
import clsx from 'clsx';

interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  source?: string;
}

const AICopilot = () => {
  const [input, setInput] = useState('');
  const [messages, setMessages] = useState<Message[]>([
    {
      id: '1',
      role: 'assistant',
      content: "Ready, Commander. I'm monitoring RELIANCE and global options flow. How can I assist with your strategy?",
    }
  ]);

  const handleSend = () => {
    if (!input.trim()) return;
    
    const userMsg: Message = { id: Date.now().toString(), role: 'user', content: input };
    setMessages(prev => [...prev, userMsg]);
    setInput('');

    // Mock AI Response
    setTimeout(() => {
      const aiMsg: Message = {
        id: (Date.now() + 1).toString(),
        role: 'assistant',
        content: `Analyzing resistance for RELIANCE... The 2960 level shows significant call writing concentration (14.2M OI). Support is strong at 2920. Options flow is leaning 62% bullish in the last 15 minutes.`,
        source: 'Derivs Scanner / Options Chain'
      };
      setMessages(prev => [...prev, aiMsg]);
    }, 800);
  };

  return (
    <div className="flex flex-col h-full bg-surface-bg border-l border-border-dark overflow-hidden">
      {/* Header */}
      <div className="h-9 px-3 bg-elevated-bg border-b border-border-dark flex items-center justify-between shrink-0">
        <div className="flex items-center space-x-2">
          <Sparkles size={14} className="text-accent-amber" />
          <span className="text-[10px] font-bold uppercase tracking-widest text-text-primary">AI Copilot <span className="text-accent-amber/60">BETA</span></span>
        </div>
        <div className="flex space-x-2 text-text-muted">
          <History size={14} className="cursor-pointer hover:text-white" />
          <ShieldCheck size={14} className="cursor-pointer hover:text-white" />
        </div>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-3 space-y-4">
        {messages.map(msg => (
          <div key={msg.id} className={clsx(
            "flex flex-col max-w-[90%]",
            msg.role === 'user' ? "ml-auto items-end" : "mr-auto items-start"
          )}>
            <div className={clsx(
              "px-3 py-2 rounded text-[11px] leading-relaxed shadow-sm border",
              msg.role === 'user' 
                ? "bg-accent-amber/10 border-accent-amber/30 text-text-primary" 
                : "bg-primary-bg border-border-dark text-text-secondary"
            )}>
              {msg.content}
            </div>
            {msg.source && (
              <span className="text-[8px] text-text-muted mt-1 uppercase font-bold tracking-tighter">Source: {msg.source}</span>
            )}
          </div>
        ))}
      </div>

      {/* Input */}
      <div className="p-3 bg-elevated-bg border-t border-border-dark">
        <div className="relative">
          <textarea 
            rows={1}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && !e.shiftKey && (e.preventDefault(), handleSend())}
            placeholder="Ask AI Copilot..."
            className="w-full bg-primary-bg border border-border-dark rounded-lg py-2 pl-3 pr-10 text-[11px] text-text-primary focus:outline-none focus:border-accent-amber resize-none placeholder:text-text-muted"
          />
          <button 
            onClick={handleSend}
            className="absolute right-2 top-2 p-1 text-accent-amber hover:bg-accent-amber/20 rounded transition-colors"
          >
            <Send size={14} />
          </button>
        </div>
        <div className="flex items-center space-x-2 mt-2">
            <span className="text-[8px] text-text-muted">Try: "Summarize RELIANCE options flow"</span>
        </div>
      </div>
    </div>
  );
};

export default AICopilot;
