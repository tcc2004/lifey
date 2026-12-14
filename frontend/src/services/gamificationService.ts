import api from "./api";

export interface PersonalBird {
  id: string;
  user_id: string;
  name: string;
  species: string;
  stage: "egg" | "chick" | "adult" | "special";
  exp: number;
  level: number;
  energy: number;
  hunger: number;
  happiness: number;
  valid_work_days: number;
  history: Array<{ action: string; exp_gained?: number; at: string }>;
}

export const gamificationService = {
  async getBird(): Promise<PersonalBird | null> {
    const res = await api.get("/workspaces/personal/bird/");
    return res.data.bird;
  },
  async createBird(payload: { name: string; species: string }): Promise<PersonalBird> {
    const res = await api.post("/workspaces/personal/bird/", payload);
    return res.data.bird;
  },
  async interact(action: "feed" | "play" | "care"): Promise<PersonalBird> {
    const res = await api.post("/workspaces/personal/bird/interact/", { action });
    return res.data.bird;
  },
  async updateName(name: string): Promise<PersonalBird> {
    const res = await api.patch("/workspaces/personal/bird/update/", { name });
    return res.data.bird;
  },
};
