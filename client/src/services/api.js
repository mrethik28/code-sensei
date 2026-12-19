import axios from "axios";

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL ?? "http://localhost:8000",
});

export const analyzeCode = async (code, language) => {
  const response = await api.post("/analyze", { code, language });
  return response.data;
};

// Feedback is fire-and-forget: a failed vote shouldn't interrupt the user.
export const sendFeedback = async ({ function_name, code, explanation, rating }) => {
  try {
    await api.post("/feedback", { function_name, code, explanation, rating });
  } catch (error) {
    console.error("Feedback Error:", error);
  }
};

export const sendChat = async (message, code_context, language, history) => {
  const response = await api.post("/chat", {
    message,
    code_context,
    language,
    history,
  });
  return response.data;
};
