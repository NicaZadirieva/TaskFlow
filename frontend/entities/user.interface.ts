export enum TenantRole {
	OWNER = 'OWNER',
	CLIENT = 'CLIENT',
	TEAM = 'TEAM'
}

export interface User {
	id: number;
	name: string;
	email: string;
	role: TenantRole;
	isActive: boolean;
	hourlyRate?: number;
	qualificationLevel?: number | null;
	login: string;
}
