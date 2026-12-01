export interface LoginTenant {
	tenant_id: number;
	name: string;
	slug: string;
}

export interface TenantSelection {
	tenants: LoginTenant[];
}
