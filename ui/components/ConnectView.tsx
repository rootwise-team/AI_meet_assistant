import React, { useState, useEffect, useCallback } from 'react';
import { IconYandex, IconArrowRight, IconCheck, IconLink } from './Icons';
import { botApi } from '../services/botApiService';
import { RecordingStatus } from '../types';

interface ActiveRecording {
  taskId: string;
  title: string;
  status: RecordingStatus;
  startedAt: Date;
}

export const ConnectView: React.FC = () => {
  const [url, setUrl] = useState('');
  const [title, setTitle] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [activeRecordings, setActiveRecordings] = useState<ActiveRecording[]>([]);

  // Poll status for all active recordings
  useEffect(() => {
    if (activeRecordings.length === 0) return;

    const pollStatuses = async () => {
      const updatedRecordings: ActiveRecording[] = [];

      for (const rec of activeRecordings) {
        try {
          const result = await botApi.getStatus(rec.taskId);
          if (result.status === 'completed' || result.status === 'failed') {
            // Remove completed/failed recordings from active list
            continue;
          }
          updatedRecordings.push({
            ...rec,
            status: result.status as RecordingStatus
          });
        } catch (e) {
          console.error('Status poll failed:', e);
          updatedRecordings.push(rec);
        }
      }

      setActiveRecordings(updatedRecordings);
    };

    const interval = setInterval(pollStatuses, 3000);
    return () => clearInterval(interval);
  }, [activeRecordings]);

  const handleConnect = async () => {
    if (!url) return;
    setError(null);
    setSuccessMessage(null);
    setIsSubmitting(true);

    try {
      const response = await botApi.startRecording(url, title || undefined);

      // Add to active recordings
      setActiveRecordings(prev => [...prev, {
        taskId: response.task_id,
        title: title || `Встреча ${response.task_id.substring(0, 8)}`,
        status: response.status as RecordingStatus,
        startedAt: new Date()
      }]);

      // Show success and reset form for next recording
      setSuccessMessage(`Запись "${title || 'Встреча'}" запущена!`);
      setUrl('');
      setTitle('');

      // Clear success message after 3 seconds
      setTimeout(() => setSuccessMessage(null), 3000);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Connection failed');
    } finally {
      setIsSubmitting(false);
    }
  };

  const getStatusText = useCallback((status: RecordingStatus) => {
    switch (status) {
      case 'starting': return 'Подключение...';
      case 'recording': return 'Запись идёт';
      case 'processing': return 'Обработка';
      default: return status;
    }
  }, []);

  const getStatusColor = useCallback((status: RecordingStatus) => {
    switch (status) {
      case 'starting': return 'bg-yellow-500';
      case 'recording': return 'bg-red-500';
      case 'processing': return 'bg-blue-500';
      default: return 'bg-zinc-500';
    }
  }, []);

  return (
    <div className="h-full flex flex-col items-center justify-center p-8 relative overflow-hidden">
      <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[600px] bg-indigo-600/10 blur-[120px] rounded-full pointer-events-none" />

      <div className="z-10 w-full max-w-2xl flex flex-col items-center animate-fade-in text-center">
        <div className="mb-8 p-4 rounded-3xl bg-white/5 border border-white/10 backdrop-blur-md shadow-2xl shadow-indigo-500/10">
           <IconLink className="text-indigo-400 w-12 h-12" strokeWidth={1} />
        </div>

        <h1 className="text-4xl md:text-6xl font-semibold tracking-tight text-white mb-4">
          Подключение к встрече
        </h1>
        <p className="text-zinc-400 text-lg md:text-xl max-w-lg mb-8 font-light">
          Можно записывать до 5 встреч одновременно
        </p>

        <div className="w-full space-y-4">
          <div className="relative group">
            <div className="absolute -inset-0.5 bg-gradient-to-r from-indigo-500 to-purple-500 rounded-2xl blur opacity-20 group-hover:opacity-40 transition duration-1000"></div>

            <div className="relative flex items-center bg-zinc-900 border border-white/10 rounded-2xl overflow-hidden shadow-2xl transition-transform duration-300 group-hover:scale-[1.01]">
              <div className="pl-6 pr-4 text-zinc-500">
                 <IconYandex className="w-6 h-6" />
              </div>
              <input
                type="text"
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                placeholder="Вставьте ссылку на телемост..."
                className="w-full py-6 bg-transparent text-xl text-white placeholder-zinc-600 outline-none font-light"
                disabled={isSubmitting}
              />
              <button
                onClick={handleConnect}
                disabled={isSubmitting || !url}
                className={`mr-2 my-2 px-8 rounded-xl h-12 flex items-center justify-center font-medium transition-all duration-300 ${
                  !isSubmitting && url
                    ? 'bg-white text-black hover:bg-indigo-50'
                    : 'bg-zinc-800 text-zinc-500 cursor-not-allowed'
                }`}
              >
                {isSubmitting ? (
                  <div className="w-5 h-5 border-2 border-zinc-500 border-t-white rounded-full animate-spin" />
                ) : (
                  <IconArrowRight className="w-5 h-5" />
                )}
              </button>
            </div>
          </div>

          <div className="relative">
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Название встречи (опционально)"
              className="w-full py-4 px-6 bg-zinc-900/50 border border-white/5 rounded-xl text-white placeholder-zinc-600 outline-none font-light focus:border-indigo-500/50 transition-colors"
              disabled={isSubmitting}
            />
          </div>
        </div>

        {/* Success message */}
        {successMessage && (
          <div className="mt-4 px-4 py-2 bg-green-500/10 border border-green-500/20 rounded-lg text-green-400 text-sm flex items-center gap-2 animate-fade-in">
            <IconCheck className="w-4 h-4" />
            {successMessage}
          </div>
        )}

        {/* Error message */}
        {error && (
          <div className="mt-4 px-4 py-2 bg-red-500/10 border border-red-500/20 rounded-lg text-red-400 text-sm">
            {error}
          </div>
        )}

        {/* Active recordings list */}
        {activeRecordings.length > 0 && (
          <div className="mt-8 w-full">
            <div className="flex items-center gap-2 mb-4">
              <span className="w-2 h-2 rounded-full bg-red-500 animate-pulse"></span>
              <span className="text-sm text-zinc-400">Активные записи ({activeRecordings.length}/5)</span>
            </div>
            <div className="space-y-2">
              {activeRecordings.map((rec) => (
                <div
                  key={rec.taskId}
                  className="flex items-center justify-between px-4 py-3 bg-zinc-900/50 border border-white/5 rounded-xl"
                >
                  <div className="flex items-center gap-3">
                    <span className={`w-2 h-2 rounded-full ${getStatusColor(rec.status)} animate-pulse`}></span>
                    <span className="text-white text-sm">{rec.title}</span>
                  </div>
                  <span className="text-xs text-zinc-500">{getStatusText(rec.status)}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* System status */}
        <div className="mt-8 flex items-center gap-2 text-sm text-zinc-500">
          <span className="w-2 h-2 rounded-full bg-green-500"></span>
          Система готова к подключению
        </div>
      </div>
    </div>
  );
};
