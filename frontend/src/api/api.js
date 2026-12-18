import { mock } from "./mockApi.js";
import { createRealApi, isMockMode } from "./realApi.js";

export { ApiError } from "./realApi.js";

const mockEnabled = isMockMode(import.meta.env.MODE, import.meta.env.VITE_USE_MOCK);
export const api = mockEnabled ? mock : createRealApi(import.meta.env.VITE_API_URL);
