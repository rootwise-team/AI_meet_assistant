export interface Protocol {
  id: string;
  title: string;
  date: string;
  duration: string;
  participants: string[];
  summary: string | null;
  sentiment: 'positive' | 'neutral' | 'negative' | 'mixed';
  topics: string[];
  status?: string;
  has_video?: boolean;
  has_audio?: boolean;
  has_transcription?: boolean;
}

export type RecordingStatus = 'idle' | 'starting' | 'recording' | 'processing' | 'completed' | 'failed';

export interface ChatMessage {
  id: string;
  role: 'user' | 'model';
  text: string;
  isTyping?: boolean;
}

export enum ViewState {
  CONNECT = 'CONNECT',
  HISTORY = 'HISTORY',
  CHAT = 'CHAT',
}

export interface IconProps {
  className?: string;
  size?: number;
  strokeWidth?: number;
}