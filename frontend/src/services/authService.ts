
import api from "./api";

import type {
  AuthResponse,
  MeResponse,
} from "../types/auth";

export interface RegisterData {
  email: string;
  password: string;
  full_name: string;
}

export interface LoginData {
  email: string;
  password: string;
}

export const authService = {
  async register(data: RegisterData) {
    const response = await api.post<AuthResponse>(
      "/auth/register/",
      data
    );

    return response.data;
  },

  async login(data: LoginData) {
    const response = await api.post<AuthResponse>(
      "/auth/login/",
      data
    );

    return response.data;
  },

  async me() {
    const response = await api.get<MeResponse>(
      "/auth/me/"
    );

    return response.data;
  },

  async logout() {
    const refresh = localStorage.getItem("lifey_refresh");

    if (refresh) {
      await api.post("/auth/logout/", { refresh });
    }
  },

  async googleLogin(credential: string) {
    const response = await api.post<AuthResponse>(
      "/auth/google/",
      { credential }
    );
    return response.data;
  },

  async verifyEmail(email: string, otp: string) {
    const response = await api.post<AuthResponse>(
      "/auth/verify-email/",
      { email, otp }
    );
    return response.data;
  },

  async resendOtp(email: string) {
    const response = await api.post(
      "/auth/resend-otp/",
      { email }
    );
    return response.data;
  },

  async forgotPassword(email: string) {
    const response = await api.post(
      "/auth/forgot-password/",
      { email }
    );
    return response.data;
  },

  async resetPassword(email: string, otp: string, new_password: string) {
    const response = await api.post(
      "/auth/reset-password/",
      { email, otp, new_password }
    );
    return response.data;
  },

  async changePassword(old_password: string, new_password: string) {
    const response = await api.post(
      "/auth/change-password/",
      { old_password, new_password }
    );
    return response.data;
  },

  async getProfile() {
    const response = await api.get("/profile/");
    return response.data;
  },

  async updateProfile(data: { full_name?: string; phone?: string; avatar?: string }) {
    const response = await api.patch("/profile/update/", data);
    return response.data;
  },

  async uploadAvatar(file: File) {
    const form = new FormData();
    form.append("avatar", file);
    const response = await api.post("/profile/avatar/", form, {
      headers: { "Content-Type": "multipart/form-data" },
    });
    return response.data;
  },

  async deleteAvatar() {
    const response = await api.delete("/profile/avatar/");
    return response.data;
  },

  async getOrganizations() {
    const response = await api.get("/organizations/");
    return response.data;
  },

  async createOrganization(name: string) {
    const response = await api.post("/organizations/", { name });
    return response.data;
  },
};
