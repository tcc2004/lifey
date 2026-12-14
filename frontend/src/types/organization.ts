
export interface Organization {
  id: string;
  name: string;
  slug: string;
  owner_id: string;
  status: string;
  created_at: string;
}

export interface PersonalWorkspace {
  id: string;
  name: string;
  type: "personal";
}

export interface OrganizationsResponse {
  success: boolean;
  personal_workspace: PersonalWorkspace;
  organizations: Organization[];
}

export interface CreateOrganizationResponse {
  success: boolean;
  message: string;
  organization: Organization;
}
