
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";

import { authService } from "../services/authService";

import type { User } from "../types/auth";

interface AuthContextType {
  user: User | null;
  loading: boolean;
  isAuthenticated: boolean;

  login: (email: string, password: string) => Promise<void>;

  register: (
    email: string,
    password: string,
    fullName: string
  ) => Promise<void>;

  googleLogin: (credential: string) => Promise<void>;

  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(
  undefined
);

export function AuthProvider({
  children,
}: {
  children: ReactNode;
}) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  const clearAuth = useCallback(() => {
    localStorage.removeItem("lifey_access");
    localStorage.removeItem("lifey_refresh");
    setUser(null);
  }, []);

  const loadUser = useCallback(async () => {
    const access = localStorage.getItem("lifey_access");
    const refresh = localStorage.getItem("lifey_refresh");

    if (!access || !refresh) {
      clearAuth();
      setLoading(false);
      return;
    }

    try {
      const response = await authService.me();
      setUser(response.user);
    } catch {
      clearAuth();
    } finally {
      setLoading(false);
    }
  }, [clearAuth]);

  useEffect(() => {
    void loadUser();
  }, [loadUser]);

  useEffect(() => {
    const handleUnauthorized = () => {
      clearAuth();
    };

    window.addEventListener(
      "lifey:unauthorized",
      handleUnauthorized
    );

    return () => {
      window.removeEventListener(
        "lifey:unauthorized",
        handleUnauthorized
      );
    };
  }, [clearAuth]);

  const login = async (
    email: string,
    password: string
  ) => {
    const response = await authService.login({
      email,
      password,
    });

    localStorage.setItem(
      "lifey_access",
      response.tokens.access
    );

    localStorage.setItem(
      "lifey_refresh",
      response.tokens.refresh
    );

    setUser(response.user);
  };

  const register = async (
    email: string,
    password: string,
    fullName: string
  ) => {
    await authService.register({
      email,
      password,
      full_name: fullName,
    });
  };

  const googleLogin = async (credential: string) => {
    const response = await authService.googleLogin(credential);
    localStorage.setItem("lifey_access", response.tokens.access);
    localStorage.setItem("lifey_refresh", response.tokens.refresh);
    setUser(response.user);
  };

  const logout = async () => {
    try {
      await authService.logout();
    } finally {
      clearAuth();
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        isAuthenticated: Boolean(user),
        login,
        register,
        googleLogin,
        logout,
        refreshUser: loadUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);

  if (!context) {
    throw new Error(
      "useAuth phải được sử dụng bên trong AuthProvider."
    );
  }

  return context;
}
