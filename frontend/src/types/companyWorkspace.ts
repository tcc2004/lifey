
export interface CompanyWorkspace {
  id: string;
  organization_id: string;
  name: string;
  type: "company";
  description: string;
  logo_url: string;
  created_at: string;
  updated_at: string;
}

export interface CompanyMembership {
  role: string;
  status: string;
}

export interface CompanyWorkspaceResponse {
  success: boolean;
  workspace: CompanyWorkspace;
  membership: CompanyMembership;
  can_manage: boolean;
}
