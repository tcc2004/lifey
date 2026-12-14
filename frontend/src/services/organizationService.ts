
import api from "./api";

import type {
  OrganizationsResponse,
  CreateOrganizationResponse,
} from "../types/organization";

export const organizationService = {
  async getOrganizations(): Promise<OrganizationsResponse> {
    const response = await api.get<OrganizationsResponse>(
      "/organizations/"
    );

    return response.data;
  },

  async createOrganization(
    name: string
  ): Promise<CreateOrganizationResponse> {
    const response = await api.post<CreateOrganizationResponse>(
      "/organizations/",
      { name }
    );

    return response.data;
  },
};
