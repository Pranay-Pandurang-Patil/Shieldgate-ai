const API_BASE_URL = "http://127.0.0.1:5050";

export async function getStats() {
  const response = await fetch(`${API_BASE_URL}/api/stats`);

  if (!response.ok) {
    throw new Error("Failed to fetch dashboard statistics");
  }

  return response.json();
}

export async function getLogs() {
  const response = await fetch(`${API_BASE_URL}/api/logs`);

  if (!response.ok) {
    throw new Error("Failed to fetch audit logs");
  }

  return response.json();
}