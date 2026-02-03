import { GoogleGenAI, Chat } from "@google/genai";
import { ChatMessage, Protocol } from "../types";

const API_KEY = process.env.API_KEY || '';

// Mock context generator based on protocols
const createSystemInstruction = (protocols: Protocol[]) => {
  const context = protocols.map(p => 
    `Date: ${p.date}\nTitle: ${p.title}\nSummary: ${p.summary}\nParticipants: ${p.participants.join(', ')}\nTopics: ${p.topics.join(', ')}`
  ).join('\n---\n');

  return `You are an executive assistant for a meeting intelligence platform named Protocol.ai.
  You have access to the following meeting history:
  
  ${context}
  
  Answer the user's questions about these meetings concisely and professionally. 
  If the answer is not in the protocols, politely state that the information is missing from the records.
  Maintain a sophisticated, helpful tone. Use Markdown for formatting.`;
};

export const createChatSession = (protocols: Protocol[]): Chat | null => {
  if (!API_KEY) {
    console.error("API Key missing");
    return null;
  }

  const ai = new GoogleGenAI({ apiKey: API_KEY });
  
  return ai.chats.create({
    model: 'gemini-3-flash-preview',
    config: {
      systemInstruction: createSystemInstruction(protocols),
    },
  });
};

export const sendMessageToGemini = async (chat: Chat, message: string): Promise<string> => {
  try {
    const result = await chat.sendMessage({ message });
    return result.text || "No response generated.";
  } catch (error) {
    console.error("Gemini Error:", error);
    return "I encountered an issue retrieving that information. Please try again.";
  }
};