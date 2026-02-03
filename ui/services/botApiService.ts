// Use environment variable or default to localhost for development
// In production, this will be set via Vite's define config
const API_BASE_URL = (import.meta as any).env?.VITE_API_URL || 'http://localhost:8000';
const API_KEY = (import.meta as any).env?.VITE_API_KEY || 'vladuliks_key';

interface RecordResponse {
  task_id: string;
  status: string;
}

interface StatusResponse {
  task_id: string;
  status: 'starting' | 'recording' | 'processing' | 'completed' | 'failed';
  started_at?: string;
  error?: string;
}

interface Protocol {
  id: string;
  title: string;
  date: string;
  duration: string;
  participants: string[];
  summary: string | null;
  sentiment: 'positive' | 'neutral' | 'negative' | 'mixed';
  topics: string[];
  status: string;
  has_video: boolean;
  has_audio: boolean;
  has_transcription: boolean;
}

interface ProtocolListResponse {
  protocols: Protocol[];
  total: number;
}

interface AskResponse {
  task_id: string;
  question: string;
  answer: string;
  model: string;
}

interface SummaryResponse {
  task_id: string;
  summary: string;
  model: string;
}

interface TranscriptionResponse {
  task_id: string;
  text: string;
}

const headers = {
  'Content-Type': 'application/json',
  'X-API-Key': API_KEY,
};

export const botApi = {
  async startRecording(url: string, title?: string, botName?: string): Promise<RecordResponse> {
    const response = await fetch(`${API_BASE_URL}/record`, {
      method: 'POST',
      headers,
      body: JSON.stringify({ url, title, bot_name: botName }),
    });
    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
      throw new Error(error.detail || 'Failed to start recording');
    }
    return response.json();
  },

  async getStatus(taskId: string): Promise<StatusResponse> {
    const response = await fetch(`${API_BASE_URL}/status/${taskId}`, { headers });
    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
      throw new Error(error.detail || 'Failed to get status');
    }
    return response.json();
  },

  async listProtocols(): Promise<Protocol[]> {
    const response = await fetch(`${API_BASE_URL}/protocols`, { headers });
    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
      throw new Error(error.detail || 'Failed to load protocols');
    }
    const data: ProtocolListResponse = await response.json();
    return data.protocols;
  },

  async getProtocol(taskId: string): Promise<Protocol> {
    const response = await fetch(`${API_BASE_URL}/protocol/${taskId}`, { headers });
    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
      throw new Error(error.detail || 'Failed to get protocol');
    }
    return response.json();
  },

  async askQuestion(taskId: string, question: string): Promise<string> {
    const response = await fetch(`${API_BASE_URL}/ask`, {
      method: 'POST',
      headers,
      body: JSON.stringify({ task_id: taskId, question }),
    });
    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
      throw new Error(error.detail || 'Failed to get answer');
    }
    const data: AskResponse = await response.json();
    return data.answer;
  },

  async getSummary(taskId: string): Promise<string> {
    const response = await fetch(`${API_BASE_URL}/summary`, {
      method: 'POST',
      headers,
      body: JSON.stringify({ task_id: taskId }),
    });
    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
      throw new Error(error.detail || 'Failed to get summary');
    }
    const data: SummaryResponse = await response.json();
    return data.summary;
  },

  async getTranscription(taskId: string): Promise<string> {
    const response = await fetch(`${API_BASE_URL}/transcription/${taskId}`, { headers });
    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
      throw new Error(error.detail || 'Failed to get transcription');
    }
    const data: TranscriptionResponse = await response.json();
    return data.text;
  },

  getVideoUrl(taskId: string): string {
    return `${API_BASE_URL}/video/${taskId}?api_key=${API_KEY}`;
  },

  getAudioUrl(taskId: string): string {
    return `${API_BASE_URL}/audio/${taskId}?api_key=${API_KEY}`;
  },

  async deleteProtocol(taskId: string): Promise<void> {
    const response = await fetch(`${API_BASE_URL}/protocol/${taskId}`, {
      method: 'DELETE',
      headers,
    });
    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
      throw new Error(error.detail || 'Failed to delete protocol');
    }
  },

  async stopRecording(taskId: string): Promise<void> {
    const response = await fetch(`${API_BASE_URL}/task/${taskId}`, {
      method: 'DELETE',
      headers,
    });
    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
      throw new Error(error.detail || 'Failed to stop recording');
    }
  },
};
