
import axios from "axios";

const api = axios.create({
  baseURL:
    import.meta.env.VITE_API_BASE_URL ||
    "http://127.0.0.1:8000/api",

  timeout: 10000,

  headers: {
    "Content-Type": "application/json",
  },
});

const publicApi = axios.create({
  baseURL:
    import.meta.env.VITE_API_BASE_URL ||
    "http://127.0.0.1:8000/api",

  timeout: 10000,

  headers: {
    "Content-Type": "application/json",
  },
});

api.interceptors.request.use((config) => {
  const access = localStorage.getItem("lifey_access");

  if (access) {
    config.headers.Authorization = `Bearer ${access}`;
  }

  return config;
});

api.interceptors.response.use(
  (response) => response,

  async (error) => {
    const originalRequest = error.config;

    const isAuthEndpoint =
      originalRequest?.url?.includes("/auth/login/") ||
      originalRequest?.url?.includes("/auth/register/") ||
      originalRequest?.url?.includes("/auth/refresh/");

    if (
      error.response?.status !== 401 ||
      originalRequest?._retry ||
      isAuthEndpoint
    ) {
      return Promise.reject(error);
    }

    originalRequest._retry = true;

    const refresh = localStorage.getItem("lifey_refresh");

    if (!refresh) {
      localStorage.removeItem("lifey_access");
      localStorage.removeItem("lifey_refresh");

      window.dispatchEvent(new Event("lifey:unauthorized"));

      return Promise.reject(error);
    }

    try {
      const response = await publicApi.post(
        "/auth/refresh/",
        { refresh }
      );

      const newAccess = response.data.tokens.access;
      const newRefresh = response.data.tokens.refresh;

      localStorage.setItem("lifey_access", newAccess);
      localStorage.setItem("lifey_refresh", newRefresh);

      originalRequest.headers.Authorization =
        `Bearer ${newAccess}`;

      return api(originalRequest);
    } catch (refreshError) {
      localStorage.removeItem("lifey_access");
      localStorage.removeItem("lifey_refresh");

      window.dispatchEvent(new Event("lifey:unauthorized"));

      return Promise.reject(refreshError);
    }
  }
);

export default api;
