export interface Executor {
	id?: number;
	userId: number;
	userName: string;
	taskId?: number;
	tenantId?: number;
	roleInTask: string;
	assignedAt?: Date;
	isActive: boolean;
	login: string;
	email: string;
	hours?: number;
	planned?: number;
	removed?: boolean;
	removeReason?: string;
	reassignedReason?: string;
	hourlyRate?: number;
}
