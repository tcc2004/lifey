
export interface User {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  is_verified?: boolean;
  auth_provider?: string;
  phone?: string;
  avatar?: string;
  created_at: string;
}

export interface Tokens {
  access: string;
  refresh: string;
  token_type: string;
  expires_in: number;
}

export interface AuthResponse {
  success: boolean;
  message: string;
  user: User;
  tokens: Tokens;
}

export interface MeResponse {
  success: boolean;
  user: User;
}
