
import api from "./api";
import type {
  CompanyWorkspaceResponse,
  CompanyWorkspace,
} from "../types/companyWorkspace";

export interface UpdateWorkspacePayload {
  name?: string;
  description?: string;
  logo_url?: string;
}

const companyWorkspaceService = {
  async getWorkspace(
    organizationId: string
  ): Promise<CompanyWorkspaceResponse> {
    const response = await api.get(
      `/organizations/${organizationId}/workspace/`
    );

    return response.data;
  },

  async updateWorkspace(
    organizationId: string,
    data: UpdateWorkspacePayload
  ): Promise<CompanyWorkspace> {
    const response = await api.patch(
      `/organizations/${organizationId}/workspace/`,
      data
    );

    return response.data.workspace;
  },
};

export default companyWorkspaceService;
