const BACKEND_URL = process.env.NEXT_PUBLIC_BACKEND_URL || "http://localhost:8000";

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const isFormData = options?.body instanceof FormData;
  const res = await fetch(`${BACKEND_URL}${path}`, {
    ...options,
    headers: {
      // Don't set Content-Type for FormData — browser sets it with the boundary
      ...(isFormData ? {} : { "Content-Type": "application/json" }),
      ...options?.headers,
    },
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ message: "Request failed" }));
    throw new Error(err.detail || err.message || `Request failed (${res.status})`);
  }
  return res.json();
}

export const api = {
  resume: {
    upload: async (userId: string, file: File) => {
      const form = new FormData();
      form.append("file", file);
      form.append("user_id", userId);
      // Use request() so Content-Type is NOT manually set (browser handles multipart boundary)
      return request("/resume/upload", { method: "POST", body: form });
    },
    getProfile: (userId: string) => request(`/resume/${userId}`),
  },

  jobs: {
    search: (userId: string, query: string) =>
      request("/jobs/search", {
        method: "POST",
        body: JSON.stringify({ user_id: userId, query }),
      }),
    list: (userId: string) => request(`/jobs/${userId}`),
    status: (userId: string) => request(`/jobs/status/${userId}`),
  },

  match: {
    run: (userId: string) =>
      request("/match/run", {
        method: "POST",
        body: JSON.stringify({ user_id: userId }),
      }),
    list: (userId: string) => request(`/match/${userId}`),
    status: (userId: string) => request(`/match/status/${userId}`),
    smartApplyEligible: (userId: string, similarityThreshold: number, contactThreshold: number) =>
      request("/match/smart-apply/eligible", {
        method: "POST",
        body: JSON.stringify({
          user_id: userId,
          similarity_threshold: similarityThreshold,
          contact_threshold: contactThreshold,
        }),
      }),
  },

  contacts: {
    discover: (userId: string, minScore = 0) =>
      request("/contacts/discover", {
        method: "POST",
        body: JSON.stringify({ user_id: userId, min_score: minScore }),
      }),
    status: (userId: string) => request(`/contacts/status/${userId}`),
  },

  export: {
    csvUrl: (userId: string) => `${BACKEND_URL}/export/csv/${userId}`,
    excelUrl: (userId: string) => `${BACKEND_URL}/export/excel/${userId}`,
  },

  emailSettings: {
    get: (userId: string) => request(`/email-settings/${userId}`),
    save: (userId: string, body: object) =>
      request(`/email-settings/${userId}`, { method: "POST", body: JSON.stringify(body) }),
    test: (userId: string) =>
      request(`/email-settings/${userId}/test`, { method: "POST" }),
    listAttachments: (userId: string) => request(`/email-settings/${userId}/attachments`),
    uploadAttachment: async (userId: string, file: File) => {
      const form = new FormData();
      form.append("file", file);
      return request(`/email-settings/${userId}/attachments`, { method: "POST", body: form });
    },
    deleteAttachment: (userId: string, attId: string) =>
      request(`/email-settings/${userId}/attachments/${attId}`, { method: "DELETE" }),
    send: (userId: string, jobId: string) =>
      request(`/email-settings/${userId}/send/${jobId}`, { method: "POST" }),
    applications: (userId: string) => request(`/email-settings/${userId}/applications`),
    checkReplies: (userId: string) => request(`/email-settings/${userId}/check-replies`, { method: "POST" }),
    contactedEmails: (userId: string) => request(`/email-settings/${userId}/contacted-emails`),
    sendBulk: (userId: string, recipients: Array<{company: string, email: string, job_title?: string}>) =>
      request(`/email-settings/${userId}/send-bulk`, { method: "POST", body: JSON.stringify({ recipients }) }),
  },
};
