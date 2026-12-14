
export interface HealthResponse {
  status: string;
  application: string;

  backend?: {
    status: string;
    framework?: string;
  };

  database?: {
    status: "connected" | "disconnected";
    name: string;
    message?: string;
  };

  timestamp?: string;
}
