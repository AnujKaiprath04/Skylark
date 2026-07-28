import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import { useAuth } from '../context/AuthContext';
import { AnalyticsChart } from '../components/AnalyticsChart';
import { 
  MessageSquare, 
  Send, 
  Plus, 
  Trash2, 
  Loader, 
  Database,
  Bot,
  User as UserIcon,
  HelpCircle
} from 'lucide-react';
import { motion } from 'framer-motion';

interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  chart_data: any[] | null;
  chart_config: any | null;
  created_at: string;
}

interface Conversation {
  id: string;
  title: string;
  messages: Message[];
}

interface Dataset {
  id: string;
  name: string;
}

export const AIChat: React.FC = () => {
  const { token } = useAuth();
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<string>('');
  
  const [inputText, setInputText] = useState('');
  const [sending, setSending] = useState(false);
  const [loadingHistory, setLoadingHistory] = useState(true);

  const messagesEndRef = useRef<HTMLDivElement>(null);

  const activeConv = conversations.find(c => c.id === activeConvId);

  // Fetch datasets
  const fetchDatasets = async () => {
    try {
      const res = await axios.get('http://localhost:8000/api/v1/datasets', {
        headers: { Authorization: `Bearer ${token}` }
      });
      setDatasets(res.data);
      if (res.data.length > 0) {
        setSelectedDatasetId(res.data[0].id);
      }
    } catch (err) {
      console.error('Failed to load datasets');
    }
  };

  // Fetch conversations
  const fetchConversations = async (selectFirst = false) => {
    try {
      const res = await axios.get('http://localhost:8000/api/v1/ai/conversations', {
        headers: { Authorization: `Bearer ${token}` }
      });
      setConversations(res.data);
      if (selectFirst && res.data.length > 0) {
        setActiveConvId(res.data[0].id);
      }
    } catch (err) {
      console.error('Failed to load conversations');
    } finally {
      setLoadingHistory(false);
    }
  };

  useEffect(() => {
    fetchDatasets();
    fetchConversations(true);
  }, [token]);

  // Scroll to bottom on new messages
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [activeConv?.messages, sending]);

  const handleCreateConversation = async () => {
    const title = prompt('Enter chat title:', `Chat ${conversations.length + 1}`);
    if (!title) return;

    try {
      const res = await axios.post(
        'http://localhost:8000/api/v1/ai/conversations',
        { title },
        { headers: { Authorization: `Bearer ${token}` } }
      );
      setConversations([res.data, ...conversations]);
      setActiveConvId(res.data.id);
    } catch (err) {
      console.error('Failed to create conversation');
    }
  };

  const handleDeleteConversation = async (id: string) => {
    if (!confirm('Are you sure you want to delete this chat?')) return;

    try {
      await axios.delete(`http://localhost:8000/api/v1/ai/conversations/${id}`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      setConversations(conversations.filter(c => c.id !== id));
      if (activeConvId === id) {
        setActiveConvId(null);
      }
    } catch (err) {
      console.error('Failed to delete conversation');
    }
  };

  const handleSendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!inputText.trim() || !activeConvId) return;

    const userText = inputText;
    setInputText('');
    setSending(true);

    // Optimistically update UI with user message
    const tempUserMsg: Message = {
      id: `temp_${Date.now()}`,
      role: 'user',
      content: userText,
      chart_data: null,
      chart_config: null,
      created_at: new Date().toISOString()
    };

    setConversations(prev => prev.map(c => {
      if (c.id === activeConvId) {
        return { ...c, messages: [...c.messages, tempUserMsg] };
      }
      return c;
    }));

    try {
      const res = await axios.post(
        `http://localhost:8000/api/v1/ai/conversations/${activeConvId}/messages`,
        {
          content: userText,
          dataset_id: selectedDatasetId || null
        },
        { headers: { Authorization: `Bearer ${token}` } }
      );

      // Replace optimistic layout with real backend response
      setConversations(prev => prev.map(c => {
        if (c.id === activeConvId) {
          // Remove temp and add real messages
          return {
            ...c,
            messages: [
              ...c.messages.filter(m => m.id !== tempUserMsg.id),
              {
                id: `user_${Date.now()}`,
                role: 'user',
                content: userText,
                chart_data: null,
                chart_config: null,
                created_at: new Date().toISOString()
              },
              res.data
            ]
          };
        }
        return c;
      }));
    } catch (err) {
      console.error('Failed to send message');
    } finally {
      setSending(false);
    }
  };

  const suggestedQueries = [
    "Summarize the general dataset trends.",
    "Which category or field has the highest value?",
    "Show me correlation details between the columns."
  ];

  return (
    <div className="h-[calc(100vh-8rem)] flex rounded-2xl overflow-hidden glass-panel border border-slate-200/50 dark:border-slate-800/50">
      {/* Sidebar: Conversation List */}
      <div className="w-80 border-r border-slate-200/50 dark:border-slate-800/50 flex flex-col bg-white/20 dark:bg-slate-900/10">
        <div className="p-4 border-b border-slate-200/50 dark:border-slate-800/50">
          <button
            onClick={handleCreateConversation}
            className="w-full flex items-center justify-center py-2.5 bg-sky-500 hover:bg-sky-600 text-white rounded-xl font-semibold shadow-lg shadow-sky-500/15 transition-all"
          >
            <Plus className="mr-2 h-4 w-4" />
            New Chat
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-3 space-y-2">
          {loadingHistory ? (
            <div className="flex justify-center py-8">
              <Loader className="animate-spin h-5 w-5 text-sky-500" />
            </div>
          ) : conversations.length === 0 ? (
            <p className="text-sm text-slate-400 text-center py-8">No chats created.</p>
          ) : (
            conversations.map((c) => (
              <div
                key={c.id}
                onClick={() => setActiveConvId(c.id)}
                className={`p-3 rounded-xl flex items-center justify-between cursor-pointer transition ${
                  activeConvId === c.id 
                    ? 'bg-sky-500/10 text-sky-600 dark:text-sky-400 border border-sky-500/20' 
                    : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100/50 dark:hover:bg-slate-800/50 border border-transparent'
                }`}
              >
                <div className="flex items-center space-x-3 min-w-0">
                  <MessageSquare className="h-4 w-4 flex-shrink-0" />
                  <span className="text-sm font-semibold truncate max-w-[150px]">{c.title}</span>
                </div>
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    handleDeleteConversation(c.id);
                  }}
                  className="p-1 hover:text-red-500 rounded transition"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            ))
          )}
        </div>
      </div>

      {/* Main Chat Area */}
      <div className="flex-1 flex flex-col bg-white/10 dark:bg-slate-950/5">
        {activeConv ? (
          <>
            {/* Header: Title & Dataset Selector */}
            <div className="h-16 border-b border-slate-200/50 dark:border-slate-800/50 px-6 flex items-center justify-between">
              <span className="font-semibold text-slate-800 dark:text-slate-100">{activeConv.title}</span>

              {/* Dataset dropdown */}
              <div className="flex items-center space-x-2">
                <Database className="h-4 w-4 text-sky-500" />
                <select
                  value={selectedDatasetId}
                  onChange={(e) => setSelectedDatasetId(e.target.value)}
                  className="text-xs bg-white/50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-800 rounded-lg p-2 outline-none focus:ring-1 focus:ring-sky-500"
                >
                  <option value="">No Dataset Linked</option>
                  {datasets.map((d) => (
                    <option key={d.id} value={d.id}>{d.name}</option>
                  ))}
                </select>
              </div>
            </div>

            {/* Messages List */}
            <div className="flex-1 overflow-y-auto p-6 space-y-6">
              {activeConv.messages.length === 0 ? (
                <div className="h-full flex flex-col items-center justify-center text-center">
                  <Bot className="h-16 w-16 text-sky-500 mb-4 animate-pulse" />
                  <h3 className="font-bold text-slate-700 dark:text-slate-300">AI BI Analyst</h3>
                  <p className="text-sm text-slate-400 mt-2 max-w-sm">
                    Select a dataset at the top and ask natural language questions like "predict revenue" or "show sales trends".
                  </p>
                </div>
              ) : (
                activeConv.messages.map((m) => (
                  <div
                    key={m.id}
                    className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}
                  >
                    <div className={`flex items-start space-x-3 max-w-[85%] ${m.role === 'user' ? 'flex-row-reverse space-x-reverse' : 'flex-row'}`}>
                      {/* Avatar */}
                      <div className={`h-8 w-8 rounded-lg flex items-center justify-center flex-shrink-0 ${
                        m.role === 'user' 
                          ? 'bg-sky-500/10 text-sky-500' 
                          : 'bg-indigo-500/10 text-indigo-500'
                      }`}>
                        {m.role === 'user' ? <UserIcon className="h-4 w-4" /> : <Bot className="h-4 w-4" />}
                      </div>

                      {/* Content Bubble */}
                      <div className="space-y-3">
                        <div className={`p-4 rounded-2xl text-sm ${
                          m.role === 'user'
                            ? 'bg-sky-500 text-white font-medium shadow-md shadow-sky-500/10'
                            : 'bg-white dark:bg-slate-900 border border-slate-200/50 dark:border-slate-800/50 text-slate-800 dark:text-slate-200'
                        }`}>
                          <p className="whitespace-pre-wrap leading-relaxed">{m.content}</p>
                        </div>

                        {/* Inline Chart */}
                        {m.role === 'assistant' && m.chart_data && m.chart_config && (
                          <div className="glass-card p-4 rounded-2xl border border-slate-200/50 dark:border-slate-800/50 min-w-[320px] md:min-w-[450px]">
                            <AnalyticsChart
                              type={m.chart_config.x_axis ? 'bar' : 'heatmap'}
                              data={m.chart_data}
                              config={{
                                x_axis: m.chart_config.x_axis,
                                y_axis: m.chart_config.y_axis,
                                title: m.chart_config.title
                              }}
                            />
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                ))
              )}
              {sending && (
                <div className="flex justify-start">
                  <div className="flex items-center space-x-3">
                    <div className="h-8 w-8 rounded-lg bg-indigo-500/10 text-indigo-500 flex items-center justify-center">
                      <Bot className="h-4 w-4 animate-spin" />
                    </div>
                    <span className="text-xs text-slate-400">Analyzing dataset and preparing executive summary...</span>
                  </div>
                </div>
              )}
              <div ref={messagesEndRef} />
            </div>

            {/* Quick Actions Suggestions */}
            {activeConv.messages.length === 0 && (
              <div className="px-6 py-3 border-t border-slate-200/50 dark:border-slate-800/50 flex flex-wrap gap-2">
                {suggestedQueries.map((query, i) => (
                  <button
                    key={i}
                    onClick={() => setInputText(query)}
                    className="flex items-center px-3 py-1.5 bg-slate-100 dark:bg-slate-900 hover:bg-sky-500/10 hover:text-sky-500 text-xs font-medium text-slate-600 dark:text-slate-400 rounded-xl transition"
                  >
                    <HelpCircle className="mr-1.5 h-3.5 w-3.5 text-slate-400" />
                    {query}
                  </button>
                ))}
              </div>
            )}

            {/* Input Form */}
            <form onSubmit={handleSendMessage} className="p-4 border-t border-slate-200/50 dark:border-slate-800/50 flex items-center space-x-3 bg-white/20 dark:bg-slate-900/10">
              <input
                type="text"
                value={inputText}
                onChange={(e) => setInputText(e.target.value)}
                placeholder="Ask me anything about your dataset..."
                disabled={sending}
                className="flex-1 text-sm bg-white/50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-800 rounded-xl p-3 focus:outline-none focus:ring-2 focus:ring-sky-500 transition disabled:opacity-50"
              />
              <button
                type="submit"
                disabled={!inputText.trim() || sending}
                className="p-3 bg-sky-500 hover:bg-sky-600 text-white rounded-xl shadow-lg shadow-sky-500/20 disabled:opacity-50 transition"
              >
                <Send className="h-4 w-4" />
              </button>
            </form>
          </>
        ) : (
          <div className="h-full flex flex-col items-center justify-center text-center">
            <MessageSquare className="h-16 w-16 text-slate-300 dark:text-slate-700" />
            <h3 className="font-semibold text-slate-700 dark:text-slate-300 mt-4">Select or Create a Chat</h3>
            <p className="text-slate-500 dark:text-slate-500 text-sm mt-2 max-w-sm">
              Use the sidebar to pick an existing conversation history or click "New Chat" to begin a fresh data interrogation.
            </p>
          </div>
        )}
      </div>
    </div>
  );
};
export default AIChat;
