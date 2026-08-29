const BASE = "/api";

async function request(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...options.headers },
    ...options,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Request failed");
  }
  return res.json();
}

export function uploadFile(file) {
  const form = new FormData();
  form.append("file", file);
  return fetch(`${BASE}/upload`, { method: "POST", body: form }).then((r) => {
    if (!r.ok) return r.json().then((e) => Promise.reject(new Error(e.detail)));
    return r.json();
  });
}

export function connectDB(dbUrl, tableName, datasetName) {
  return request("/connect-db", {
    method: "POST",
    body: JSON.stringify({ db_url: dbUrl, table_name: tableName, dataset_name: datasetName }),
  });
}

export function generateSynthetic(datasetName, numTransactions, dateStart, dateEnd) {
  return request("/generate-synthetic", {
    method: "POST",
    body: JSON.stringify({
      dataset_name: datasetName,
      num_transactions: numTransactions,
      date_start: dateStart,
      date_end: dateEnd,
    }),
  });
}

export function getDatasets() {
  return request("/datasets");
}

export function analyzeDataset(datasetId) {
  return request(`/analyze/${datasetId}`, { method: "POST" });
}

export function getAnalysis(analysisId) {
  return request(`/analysis/${analysisId}`);
}

export function getAnalyses() {
  return request("/analyses");
}