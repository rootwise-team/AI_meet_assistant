import React, { useState, useEffect } from 'react';
import { Protocol } from '../types';
import { IconSparkles } from './Icons';
import { botApi } from '../services/botApiService';

const IconVideo: React.FC<{ className?: string; size?: number }> = ({ className, size = 16 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" className={className}>
    <polygon points="23 7 16 12 23 17 23 7" />
    <rect x="1" y="5" width="15" height="14" rx="2" ry="2" />
  </svg>
);

const IconMusic: React.FC<{ className?: string; size?: number }> = ({ className, size = 16 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" className={className}>
    <path d="M9 18V5l12-2v13" />
    <circle cx="6" cy="18" r="3" />
    <circle cx="18" cy="16" r="3" />
  </svg>
);

const IconX: React.FC<{ className?: string; size?: number }> = ({ className, size = 24 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
    <line x1="18" y1="6" x2="6" y2="18" />
    <line x1="6" y1="6" x2="18" y2="18" />
  </svg>
);

const IconFileText: React.FC<{ className?: string; size?: number }> = ({ className, size = 16 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" className={className}>
    <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
    <polyline points="14 2 14 8 20 8" />
    <line x1="16" y1="13" x2="8" y2="13" />
    <line x1="16" y1="17" x2="8" y2="17" />
    <polyline points="10 9 9 9 8 9" />
  </svg>
);

const IconUsers: React.FC<{ className?: string; size?: number }> = ({ className, size = 16 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" className={className}>
    <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
    <circle cx="9" cy="7" r="4" />
    <path d="M23 21v-2a4 4 0 0 0-3-3.87" />
    <path d="M16 3.13a4 4 0 0 1 0 7.75" />
  </svg>
);

const IconDownload: React.FC<{ className?: string; size?: number }> = ({ className, size = 16 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" className={className}>
    <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
    <polyline points="7 10 12 15 17 10" />
    <line x1="12" y1="15" x2="12" y2="3" />
  </svg>
);

const IconTrash: React.FC<{ className?: string; size?: number }> = ({ className, size = 16 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" className={className}>
    <polyline points="3 6 5 6 21 6" />
    <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
    <line x1="10" y1="11" x2="10" y2="17" />
    <line x1="14" y1="11" x2="14" y2="17" />
  </svg>
);

const IconChevronDown: React.FC<{ className?: string; size?: number }> = ({ className, size = 16 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
    <polyline points="6 9 12 15 18 9" />
  </svg>
);

// Simple markdown parser for bold text and lists
const parseMarkdown = (text: string): React.ReactNode[] => {
  const parts: React.ReactNode[] = [];
  const regex = /\*\*(.+?)\*\*/g;
  let lastIndex = 0;
  let match;
  let key = 0;

  while ((match = regex.exec(text)) !== null) {
    if (match.index > lastIndex) {
      parts.push(text.slice(lastIndex, match.index));
    }
    parts.push(<strong key={key++} className="text-white font-semibold">{match[1]}</strong>);
    lastIndex = match.index + match[0].length;
  }
  if (lastIndex < text.length) {
    parts.push(text.slice(lastIndex));
  }

  return parts.length > 0 ? parts : [text];
};

// Parse text with line breaks and bullets
const formatSummary = (text: string): React.ReactNode => {
  const lines = text.split('\n').filter(line => line.trim());

  return (
    <div className="space-y-2">
      {lines.map((line, i) => {
        const trimmed = line.trim();
        const isBullet = trimmed.startsWith('* ') || trimmed.startsWith('- ');
        const content = isBullet ? trimmed.slice(2) : trimmed;

        return (
          <div key={i} className={isBullet ? 'flex gap-2' : ''}>
            {isBullet && <span className="text-indigo-400 flex-shrink-0">•</span>}
            <span>{parseMarkdown(content)}</span>
          </div>
        );
      })}
    </div>
  );
};

// Get first line of text for preview
const getPreview = (text: string, maxLength = 100): string => {
  const firstLine = text.split('\n')[0] || '';
  const cleaned = firstLine.replace(/\*\*/g, '');
  return cleaned.length > maxLength ? cleaned.slice(0, maxLength) + '...' : cleaned;
};

type TabType = 'summary' | 'transcription' | 'video' | 'audio';

type SortOption = 'date-desc' | 'date-asc';

const sortOptions: { value: SortOption; label: string }[] = [
  { value: 'date-desc', label: 'Сначала новые' },
  { value: 'date-asc', label: 'Сначала старые' },
];

interface DeleteConfirmModalProps {
  protocol: Protocol;
  onConfirm: () => void;
  onCancel: () => void;
  isDeleting: boolean;
}

const DeleteConfirmModal: React.FC<DeleteConfirmModalProps> = ({ protocol, onConfirm, onCancel, isDeleting }) => {
  useEffect(() => {
    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !isDeleting) onCancel();
    };
    window.addEventListener('keydown', handleEscape);
    return () => window.removeEventListener('keydown', handleEscape);
  }, [onCancel, isDeleting]);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div className="absolute inset-0 bg-black/80 backdrop-blur-sm" onClick={!isDeleting ? onCancel : undefined} />
      <div className="relative bg-zinc-900 rounded-2xl border border-white/10 shadow-2xl p-6 max-w-md w-full animate-scale-in">
        <div className="flex items-center gap-3 mb-4">
          <div className="w-12 h-12 rounded-full bg-red-500/10 flex items-center justify-center">
            <IconTrash size={24} className="text-red-400" />
          </div>
          <div>
            <h3 className="text-lg font-semibold text-white">Удалить запись?</h3>
            <p className="text-sm text-zinc-400">Это действие нельзя отменить</p>
          </div>
        </div>
        <p className="text-zinc-300 mb-6">
          Будут удалены все файлы записи <span className="font-medium text-white">"{protocol.title}"</span>: видео, аудио, транскрипция и саммари.
        </p>
        <div className="flex gap-3 justify-end">
          <button
            onClick={onCancel}
            disabled={isDeleting}
            className="px-4 py-2 rounded-lg bg-zinc-800 text-zinc-300 hover:bg-zinc-700 transition-colors disabled:opacity-50"
          >
            Отмена
          </button>
          <button
            onClick={onConfirm}
            disabled={isDeleting}
            className="px-4 py-2 rounded-lg bg-red-600 text-white hover:bg-red-500 transition-colors disabled:opacity-50 flex items-center gap-2"
          >
            {isDeleting ? (
              <>
                <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                Удаление...
              </>
            ) : (
              <>
                <IconTrash size={16} />
                Удалить
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  );
};

interface ProtocolModalProps {
  protocol: Protocol;
  onClose: () => void;
}

const ProtocolModal: React.FC<ProtocolModalProps> = ({ protocol, onClose }) => {
  const [activeTab, setActiveTab] = useState<TabType>('summary');
  const [transcription, setTranscription] = useState<string | null>(null);
  const [loadingTranscription, setLoadingTranscription] = useState(false);

  const sentimentLabel = {
    positive: { text: 'Позитивная', color: 'text-green-400', bg: 'bg-green-500/10' },
    negative: { text: 'Негативная', color: 'text-red-400', bg: 'bg-red-500/10' },
    neutral: { text: 'Нейтральная', color: 'text-yellow-400', bg: 'bg-yellow-500/10' },
    mixed: { text: 'Смешанная', color: 'text-orange-400', bg: 'bg-orange-500/10' },
  }[protocol.sentiment] || { text: 'Неизвестно', color: 'text-zinc-400', bg: 'bg-zinc-500/10' };

  useEffect(() => {
    if (activeTab === 'transcription' && protocol.has_transcription && !transcription) {
      setLoadingTranscription(true);
      botApi.getTranscription(protocol.id)
        .then(setTranscription)
        .catch(() => setTranscription('Ошибка загрузки транскрипции'))
        .finally(() => setLoadingTranscription(false));
    }
  }, [activeTab, protocol.id, protocol.has_transcription, transcription]);

  // Close on Escape
  useEffect(() => {
    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', handleEscape);
    return () => window.removeEventListener('keydown', handleEscape);
  }, [onClose]);

  const tabs: { id: TabType; label: string; icon: React.ReactNode; available: boolean }[] = [
    { id: 'summary', label: 'Саммари', icon: <IconFileText size={18} />, available: true },
    { id: 'transcription', label: 'Транскрипция', icon: <IconFileText size={18} />, available: protocol.has_transcription || false },
    { id: 'video', label: 'Видео', icon: <IconVideo size={18} />, available: protocol.has_video || false },
    { id: 'audio', label: 'Аудио', icon: <IconMusic size={18} />, available: protocol.has_audio || false },
  ];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 sm:p-6 lg:p-8">
      {/* Backdrop */}
      <div
        className="absolute inset-0 bg-black/80 backdrop-blur-sm animate-fade-in"
        onClick={onClose}
      />

      {/* Modal */}
      <div className="relative w-full max-w-5xl h-[90vh] bg-zinc-900 rounded-2xl border border-white/10 shadow-2xl flex flex-col animate-scale-in">
        {/* Header */}
        <div className="flex items-start justify-between p-6 border-b border-white/10">
          <div className="flex-1 pr-4">
            <div className="flex items-center gap-3 mb-2">
              <span className="px-3 py-1 rounded-full text-xs font-medium bg-white/5 border border-white/5 text-zinc-400">
                {protocol.date}
              </span>
              <span className={`px-3 py-1 rounded-full text-xs font-medium ${sentimentLabel.bg} ${sentimentLabel.color}`}>
                {sentimentLabel.text}
              </span>
              <span className="text-xs text-zinc-500 font-mono">{protocol.duration}</span>
            </div>
            <h2 className="text-2xl font-semibold text-white">{protocol.title}</h2>
            {protocol.participants.length > 0 && (
              <div className="flex items-center gap-2 mt-3 text-sm text-zinc-400">
                <IconUsers size={16} />
                <span>{protocol.participants.join(', ')}</span>
              </div>
            )}
          </div>
          <button
            onClick={onClose}
            className="p-2 rounded-lg hover:bg-white/5 text-zinc-400 hover:text-white transition-colors"
          >
            <IconX size={24} />
          </button>
        </div>

        {/* Tabs */}
        <div className="flex border-b border-white/10 px-6">
          {tabs.map(tab => (
            <button
              key={tab.id}
              onClick={() => tab.available && setActiveTab(tab.id)}
              disabled={!tab.available}
              className={`flex items-center gap-2 px-4 py-3 text-sm font-medium border-b-2 -mb-px transition-colors ${
                activeTab === tab.id
                  ? 'border-indigo-500 text-white'
                  : tab.available
                    ? 'border-transparent text-zinc-400 hover:text-white hover:border-zinc-600'
                    : 'border-transparent text-zinc-600 cursor-not-allowed'
              }`}
            >
              {tab.icon}
              {tab.label}
              {!tab.available && <span className="text-xs text-zinc-600">(нет)</span>}
            </button>
          ))}
        </div>

        {/* Content */}
        <div className="flex-1 min-h-0 overflow-y-auto p-6">
          {/* Summary Tab */}
          {activeTab === 'summary' && (
            <div className="space-y-6 animate-fade-in">
              {protocol.topics.length > 0 && (
                <div className="flex flex-wrap gap-2">
                  {protocol.topics.map(t => (
                    <span key={t} className="text-xs text-indigo-300 bg-indigo-500/10 px-3 py-1.5 rounded-full border border-indigo-500/20">
                      #{t}
                    </span>
                  ))}
                </div>
              )}
              <div className="text-zinc-300 leading-relaxed">
                {protocol.summary ? formatSummary(protocol.summary) : (
                  <p className="text-zinc-500 italic">Саммари ещё не сгенерировано</p>
                )}
              </div>
            </div>
          )}

          {/* Transcription Tab */}
          {activeTab === 'transcription' && (
            <div className="animate-fade-in">
              {loadingTranscription ? (
                <div className="flex items-center justify-center py-12">
                  <div className="w-8 h-8 border-2 border-zinc-700 border-t-indigo-500 rounded-full animate-spin" />
                </div>
              ) : transcription ? (
                <div className="text-zinc-300 leading-relaxed whitespace-pre-wrap font-mono text-sm bg-zinc-800/50 rounded-lg p-4 max-h-[60vh] overflow-y-auto">
                  {transcription}
                </div>
              ) : (
                <p className="text-zinc-500 italic text-center py-12">Транскрипция недоступна</p>
              )}
            </div>
          )}

          {/* Video Tab */}
          {activeTab === 'video' && (
            <div className="animate-fade-in">
              {protocol.has_video ? (
                <div className="space-y-4">
                  <video
                    controls
                    className="w-full rounded-lg bg-black"
                    src={botApi.getVideoUrl(protocol.id)}
                  >
                    Ваш браузер не поддерживает видео
                  </video>
                  <a
                    href={botApi.getVideoUrl(protocol.id)}
                    download
                    className="inline-flex items-center gap-2 px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-white rounded-lg text-sm transition-colors"
                  >
                    <IconDownload size={16} />
                    Скачать видео
                  </a>
                </div>
              ) : (
                <p className="text-zinc-500 italic text-center py-12">Видео недоступно</p>
              )}
            </div>
          )}

          {/* Audio Tab */}
          {activeTab === 'audio' && (
            <div className="animate-fade-in">
              {protocol.has_audio ? (
                <div className="space-y-4">
                  <audio
                    controls
                    className="w-full"
                    src={botApi.getAudioUrl(protocol.id)}
                  >
                    Ваш браузер не поддерживает аудио
                  </audio>
                  <a
                    href={botApi.getAudioUrl(protocol.id)}
                    download
                    className="inline-flex items-center gap-2 px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-white rounded-lg text-sm transition-colors"
                  >
                    <IconDownload size={16} />
                    Скачать аудио
                  </a>
                </div>
              ) : (
                <p className="text-zinc-500 italic text-center py-12">Аудио недоступно</p>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

interface ProtocolCardProps {
  protocol: Protocol;
  onClick: () => void;
  onDelete: () => void;
  delay: number;
}

const isActiveStatus = (status: string | undefined) => {
  return status === 'recording' || status === 'processing' || status === 'starting';
};

const ProtocolCard: React.FC<ProtocolCardProps> = ({ protocol, onClick, onDelete, delay }) => {
  const isActive = isActiveStatus(protocol.status);

  const statusLabel = {
    completed: { text: 'Завершено', color: 'text-green-400', bg: 'bg-green-500/10' },
    recording: { text: 'Запись', color: 'text-red-400', bg: 'bg-red-500/10' },
    starting: { text: 'Подключение', color: 'text-yellow-400', bg: 'bg-yellow-500/10' },
    processing: { text: 'Обработка', color: 'text-blue-400', bg: 'bg-blue-500/10' },
    failed: { text: 'Ошибка', color: 'text-red-400', bg: 'bg-red-500/10' },
  }[protocol.status || ''] || { text: protocol.status || '', color: 'text-zinc-400', bg: 'bg-zinc-500/10' };

  const handleDelete = (e: React.MouseEvent) => {
    e.stopPropagation();
    onDelete();
  };

  return (
    <div
      className="group relative animate-fade-in cursor-pointer"
      style={{ animationDelay: `${delay}ms` }}
      onClick={onClick}
    >
      {/* Pulsing border for active recordings */}
      {isActive && (
        <div className="absolute -inset-0.5 bg-gradient-to-r from-red-500 to-orange-500 rounded-2xl opacity-75 animate-pulse" />
      )}
      <div className={`absolute -inset-px bg-gradient-to-b from-white/10 to-transparent rounded-2xl opacity-0 group-hover:opacity-100 transition duration-500 ${isActive ? 'hidden' : ''}`} />
      <div className={`relative h-full glass-panel rounded-2xl p-5 transition-all duration-300 group-hover:-translate-y-1 group-hover:shadow-lg group-hover:shadow-indigo-500/5 ${isActive ? 'border-red-500/50' : ''}`}>
        {/* Delete button */}
        {!isActive && (
          <button
            onClick={handleDelete}
            className="absolute top-3 right-3 p-2 rounded-lg bg-zinc-800/80 text-zinc-500 hover:text-red-400 hover:bg-red-500/10 opacity-0 group-hover:opacity-100 transition-all z-10"
            title="Удалить запись"
          >
            <IconTrash size={16} />
          </button>
        )}
        {/* Header */}
        <div className="flex justify-between items-start mb-3">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="px-2.5 py-1 rounded-full text-xs font-medium bg-white/5 border border-white/5 text-zinc-400">
              {protocol.date}
            </span>
            {statusLabel.text && (
              <span className={`px-2 py-1 rounded-full text-xs font-medium ${statusLabel.bg} ${statusLabel.color} ${isActive ? 'animate-pulse' : ''}`}>
                {isActive && <span className="inline-block w-1.5 h-1.5 rounded-full bg-current mr-1.5 animate-pulse"></span>}
                {statusLabel.text}
              </span>
            )}
          </div>
          <div className={`w-2 h-2 rounded-full flex-shrink-0 ml-2 ${
            protocol.sentiment === 'positive' ? 'bg-green-500 shadow-[0_0_10px_rgba(34,197,94,0.5)]' :
            protocol.sentiment === 'negative' ? 'bg-red-500' : 'bg-yellow-500'
          }`} />
        </div>

        {/* Title */}
        <h3 className="text-lg font-semibold text-white tracking-tight leading-snug mb-2 line-clamp-2">
          {protocol.title}
        </h3>

        {/* Preview */}
        <p className="text-zinc-500 text-sm leading-relaxed mb-4 line-clamp-2">
          {protocol.summary ? getPreview(protocol.summary) : 'Нажмите для просмотра'}
        </p>

        {/* Footer */}
        <div className="flex items-center justify-between pt-3 border-t border-white/5">
          {/* Media indicators */}
          <div className="flex gap-2">
            {protocol.has_video && (
              <span className="flex items-center gap-1 text-xs text-zinc-500">
                <IconVideo size={12} />
              </span>
            )}
            {protocol.has_audio && (
              <span className="flex items-center gap-1 text-xs text-zinc-500">
                <IconMusic size={12} />
              </span>
            )}
            {protocol.has_transcription && (
              <span className="flex items-center gap-1 text-xs text-zinc-500">
                <IconFileText size={12} />
              </span>
            )}
          </div>

          {/* Participants & Duration */}
          <div className="flex items-center gap-3">
            {protocol.participants.length > 0 && (
              <div className="flex -space-x-1.5">
                {protocol.participants.slice(0, 3).map((p, i) => (
                  <div
                    key={i}
                    className="w-5 h-5 rounded-full bg-zinc-800 border border-zinc-900 flex items-center justify-center text-[10px] text-white font-medium"
                    title={p}
                  >
                    {p[0]?.toUpperCase()}
                  </div>
                ))}
                {protocol.participants.length > 3 && (
                  <div className="w-5 h-5 rounded-full bg-zinc-700 border border-zinc-900 flex items-center justify-center text-[10px] text-zinc-400">
                    +{protocol.participants.length - 3}
                  </div>
                )}
              </div>
            )}
            <span className="text-xs text-zinc-600 font-mono">{protocol.duration}</span>
          </div>
        </div>
      </div>
    </div>
  );
};

const LoadingSpinner: React.FC = () => (
  <div className="h-full flex items-center justify-center">
    <div className="flex flex-col items-center gap-4">
      <div className="w-8 h-8 border-2 border-zinc-700 border-t-indigo-500 rounded-full animate-spin" />
      <span className="text-zinc-500">Загрузка протоколов...</span>
    </div>
  </div>
);

const ErrorDisplay: React.FC<{ message: string; onRetry: () => void }> = ({ message, onRetry }) => (
  <div className="h-full flex items-center justify-center">
    <div className="flex flex-col items-center gap-4 text-center">
      <div className="text-red-400">{message}</div>
      <button
        onClick={onRetry}
        className="px-4 py-2 bg-zinc-800 hover:bg-zinc-700 text-white rounded-lg transition-colors"
      >
        Повторить
      </button>
    </div>
  </div>
);

export const HistoryView: React.FC = () => {
  const [protocols, setProtocols] = useState<Protocol[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedProtocol, setSelectedProtocol] = useState<Protocol | null>(null);
  const [sortBy, setSortBy] = useState<SortOption>('date-desc');
  const [showSortDropdown, setShowSortDropdown] = useState(false);
  const [protocolToDelete, setProtocolToDelete] = useState<Protocol | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);

  const sortProtocols = (data: Protocol[], sort: SortOption): Protocol[] => {
    const sorted = [...data];

    // Always put active recordings first
    sorted.sort((a, b) => {
      const aActive = isActiveStatus(a.status);
      const bActive = isActiveStatus(b.status);
      if (aActive && !bActive) return -1;
      if (!aActive && bActive) return 1;

      // Then apply selected sort
      if (sort === 'date-asc') {
        return new Date(a.date).getTime() - new Date(b.date).getTime();
      }
      return new Date(b.date).getTime() - new Date(a.date).getTime();
    });

    return sorted;
  };

  const fetchProtocols = async (showLoading = true) => {
    if (showLoading) setLoading(true);
    setError(null);
    try {
      const data = await botApi.listProtocols();
      setProtocols(sortProtocols(data, sortBy));
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load protocols');
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async () => {
    if (!protocolToDelete) return;

    setIsDeleting(true);
    try {
      await botApi.deleteProtocol(protocolToDelete.id);
      setProtocols(prev => prev.filter(p => p.id !== protocolToDelete.id));
      setProtocolToDelete(null);
    } catch (e) {
      alert(e instanceof Error ? e.message : 'Ошибка удаления');
    } finally {
      setIsDeleting(false);
    }
  };

  const handleSortChange = (newSort: SortOption) => {
    setSortBy(newSort);
    setProtocols(prev => sortProtocols(prev, newSort));
    setShowSortDropdown(false);
  };

  useEffect(() => {
    fetchProtocols();

    // Auto-refresh every 5 seconds to show active recordings status
    const interval = setInterval(() => {
      fetchProtocols(false); // Don't show loading spinner on auto-refresh
    }, 5000);

    return () => clearInterval(interval);
  }, []);

  if (loading) return <LoadingSpinner />;
  if (error) return <ErrorDisplay message={error} onRetry={fetchProtocols} />;

  return (
    <>
      <div className="h-full overflow-y-auto p-8 lg:p-12">
        <div className="max-w-6xl mx-auto">
          <header className="mb-12 flex flex-col sm:flex-row sm:items-end justify-between gap-4">
            <div>
              <h2 className="text-3xl font-semibold text-white mb-2">Архив протоколов</h2>
              <div className="flex items-center gap-4">
                <p className="text-zinc-400">Доступно {protocols.length} сессий</p>
                {protocols.filter(p => isActiveStatus(p.status)).length > 0 && (
                  <span className="flex items-center gap-2 px-3 py-1 rounded-full bg-red-500/10 border border-red-500/20 text-red-400 text-sm">
                    <span className="w-2 h-2 rounded-full bg-red-500 animate-pulse"></span>
                    {protocols.filter(p => isActiveStatus(p.status)).length} активных
                  </span>
                )}
              </div>
            </div>
            <div className="flex items-center gap-3">
              {/* Sort dropdown */}
              <div className="relative">
                <button
                  onClick={() => setShowSortDropdown(!showSortDropdown)}
                  className="flex items-center gap-2 px-4 py-2 rounded-full bg-zinc-800/50 border border-white/10 text-zinc-300 text-sm hover:bg-zinc-800 transition-colors"
                >
                  <span>{sortOptions.find(o => o.value === sortBy)?.label}</span>
                  <IconChevronDown size={16} className={`transition-transform ${showSortDropdown ? 'rotate-180' : ''}`} />
                </button>
                {showSortDropdown && (
                  <>
                    <div className="fixed inset-0 z-10" onClick={() => setShowSortDropdown(false)} />
                    <div className="absolute right-0 top-full mt-2 w-48 bg-zinc-800 border border-white/10 rounded-xl shadow-xl z-20 overflow-hidden animate-fade-in">
                      {sortOptions.map(option => (
                        <button
                          key={option.value}
                          onClick={() => handleSortChange(option.value)}
                          className={`w-full px-4 py-2.5 text-left text-sm transition-colors ${
                            sortBy === option.value
                              ? 'bg-indigo-600/20 text-indigo-300'
                              : 'text-zinc-300 hover:bg-zinc-700'
                          }`}
                        >
                          {option.label}
                        </button>
                      ))}
                    </div>
                  </>
                )}
              </div>
              <button
                onClick={() => fetchProtocols()}
                className="flex items-center gap-2 px-4 py-2 rounded-full bg-indigo-600/10 border border-indigo-500/20 text-indigo-400 text-sm hover:bg-indigo-600/20 transition-colors"
              >
                <IconSparkles size={16} />
                <span>Обновить</span>
              </button>
            </div>
          </header>

          {protocols.length === 0 ? (
            <div className="text-center py-12">
              <p className="text-zinc-500">Записей пока нет. Начните запись на вкладке "Подключение".</p>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {protocols.map((p, idx) => (
                <ProtocolCard
                  key={p.id}
                  protocol={p}
                  delay={idx * 100}
                  onClick={() => setSelectedProtocol(p)}
                  onDelete={() => setProtocolToDelete(p)}
                />
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Protocol Modal */}
      {selectedProtocol && (
        <ProtocolModal
          protocol={selectedProtocol}
          onClose={() => setSelectedProtocol(null)}
        />
      )}

      {/* Delete Confirmation Modal */}
      {protocolToDelete && (
        <DeleteConfirmModal
          protocol={protocolToDelete}
          onConfirm={handleDelete}
          onCancel={() => setProtocolToDelete(null)}
          isDeleting={isDeleting}
        />
      )}
    </>
  );
};
