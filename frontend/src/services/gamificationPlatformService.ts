import api from "./api";

export interface GamificationMission {
  id: string;
  title: string;
  kind: string;
  target: number;
  reward_exp: number;
}

export const gamificationPlatformService = {
  async getState() {
    const res = await api.get("/gamification/state/");
    return res.data;
  },
  async claimMission(missionId: string) {
    const res = await api.post(`/gamification/missions/${missionId}/claim/`);
    return res.data;
  },
  async getNotifications() {
    const res = await api.get("/notifications/");
    return res.data.notifications || [];
  },
  async markNotificationsRead(id?: string) {
    await api.post("/notifications/", id ? { id } : {});
  },
  async getDashboard() {
    const res = await api.get("/dashboard/personal/");
    return res.data.dashboard;
  },
  async askAi(prompt: string) {
    const res = await api.post("/ai/assistant/", { prompt });
    return res.data.answer;
  },
  async getCompanyBird(orgId: string) {
    const res = await api.get(`/organizations/${orgId}/gamification/company-bird/`);
    return res.data.bird;
  },
  async createCompanyBird(orgId: string, name: string) {
    const res = await api.post(`/organizations/${orgId}/gamification/company-bird/`, { name });
    return res.data.bird;
  },
};
